"""Versioned city snapshots. All mutations share a nonblocking process lock."""
import contextlib
import fcntl
import os
import re
import shutil
import tempfile
import unicodedata
from datetime import datetime,timezone
from pathlib import Path
from .files import ROOT,BASE,UTOPIAS,RESPONSES,load,lookup,write
from .ledger import verify_ledger

SLUG=re.compile(r"^[a-z0-9]+(?:[-_][a-z0-9]+)*$")
def valid_slug(slug):
    if not isinstance(slug,str) or len(slug)>80 or not SLUG.fullmatch(slug):raise ValueError("Invalid utopia name")
    return slug

class Store:
    def __init__(self,root=UTOPIAS,work=None,responses=RESPONSES,call_log=None,draft=None):
        self.root=Path(root)
        self.work=Path(work or ROOT/"log/utopia-work")
        self.responses=Path(responses)
        self.call_log=Path(call_log) if call_log else self.responses.parent/"calls.jsonl"
        self.root.mkdir(parents=True,exist_ok=True)
        self.work.mkdir(parents=True,exist_ok=True)
        self.draft=Path(draft) if draft else self.root/"_draft"
        self.draft.parent.mkdir(parents=True,exist_ok=True)
    @contextlib.contextmanager
    def lease(self):
        with (self.work/"write.lock").open("a") as f:
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise RuntimeError("A city update is in progress") from None
            try:yield
            finally:fcntl.flock(f,fcntl.LOCK_UN)
    def state(self):
        return load(self.draft/"state.json") if (self.draft/"state.json").exists() else {"head":0,"rounds":[]}
    def index(self):
        # Directory metadata is the source of truth; rebuild a lost or stale static index.
        metas=[load(p) for p in self.root.glob("*/meta.json") if SLUG.fullmatch(p.parent.name)]
        return sorted(metas,key=lambda m:m["slug"])
    @contextlib.contextmanager
    def staging(self):
        with tempfile.TemporaryDirectory(dir=self.work) as tmp:
            folder=Path(tmp)/"snapshot"
            folder.mkdir()
            yield folder
    def replace(self,source,target):
        target=Path(target)
        backup=self.work/("previous-"+target.name)
        # Recover a previous process interrupted between renames.
        if backup.exists() and not target.exists():os.replace(backup,target)
        if backup.exists():shutil.rmtree(backup)
        if target.exists():os.replace(target,backup)
        try:os.replace(source,target)
        except OSError:
            if backup.exists():os.replace(backup,target)
            raise
        if backup.exists():shutil.rmtree(backup)
    def validate(self,folder):
        from jsonschema import validate
        state=load(folder/"state.json")
        validate(state,load(ROOT/"schemas/state.schema.json"))
        head=state["head"]
        if head>len(state["rounds"]):raise ValueError("Head exceeds recorded rounds")
        fs=load(folder/"interventions.geojson")["features"]
        from .geometry import validate_city_features
        validate_city_features(fs)
        from json import loads
        rows={r["call_id"]:r for r in map(loads,self.call_log.read_text().splitlines()) if r.get("call_id") and not r.get("pending")}
        logged=set(rows)
        boundary_ref=load(BASE/"numbers.json")["city.boundary_ref"]["value"]

        def saved_chain(ids, prior):
            features=[]
            for rid in ids:
                row=rows[rid]
                if row["tool"]!="save_shapes" or row["args"].get("append_to")!=prior:
                    raise ValueError("Broken append_to receipt")
                prior=load(self.responses/(rid+".json"))["payload"]["ref"]
                features.extend(row["args"]["features"])
            return prior,features

        def receipt_sites(rid,ref):
            row=rows[rid]
            if (row["tool"]!="read_sites" or row["args"]["sites_ref"]!=ref
                    or row["args"]["boundary_ref"]!=boundary_ref):
                raise ValueError("Invalid site readback receipt")
            return load(self.responses/(rid+".json"))["payload"]["sites"]

        final=load(folder/"ledger.json")
        verify_ledger(final,fs,self.responses,logged)
        validate(final,load(ROOT/"schemas/ledger.schema.json"))
        parent=None
        count=0
        for i,r in enumerate(state["rounds"][:head],1):
            if r["round"]!=i or not r["state_ref"]:raise ValueError("Broken round chain")
            verify_ledger(r["ledger"],fs,self.responses,logged)
            if any(x not in logged for x in r["save_call_ids"]):raise ValueError("Missing state receipt")
            if "parent_ref" in r:
                if parent!=r["parent_ref"]:raise ValueError("Broken parent state ref")
                parent,added=saved_chain(r["save_call_ids"],parent)
                current={f["id"]:f for f in fs if f["properties"]["round"]==i}
                if {f["id"] for f in added}!=set(current) or len(added)!=len(current):raise ValueError("Saved feature IDs differ from the round")
                measured={f["id"]:f for f in added if f["properties"]["effect_class"]!="none"}
                if measured:
                    draft_ref,draft=saved_chain(r["draft_save_call_ids"],None)
                    if draft_ref!=r["draft_ref"] or {f["id"] for f in draft}!=set(measured):
                        raise ValueError("Draft reference or feature IDs differ from the round")
                    for f in draft:
                        kind=f["properties"]["effect_class"]
                        if f["geometry"]!=measured[f["id"]]["geometry"] or ("residents" in f["properties"])!=(kind=="house"):
                            raise ValueError("Invalid draft geometry or provisional residents")
                    graded={}
                    for rid in r["grade_call_ids"]:
                        sites=receipt_sites(rid,draft_ref)
                        layers=tuple(rows[rid]["args"]["layers"])
                        graded.setdefault(layers,[]).extend(v["id"] for v in sites if v["outside_boundary"] is False)
                    if not graded or any(sorted(ids)!=sorted(measured) for ids in graded.values()):
                        raise ValueError("Draft grading does not cover all measured features")
                expected={}
                for f in added:
                    p=f["properties"];local=current[f["id"]]
                    if f["geometry"]!=local["geometry"] or any(local["properties"].get(k)!=v for k,v in p.items()):raise ValueError("Feature differs from saved state: "+f["id"])
                    if p["effect_class"]=="relocate_out" and "residents" in p:raise ValueError("Clearance carries a design population")
                    expected[f["id"]]=local["properties"].get("residents")
                if parent!=r["state_ref"] or count+len(added)!=r["feature_count"]:raise ValueError("State feature count or final ref differs")
                echoes=[]
                for rid in r.get("echo_call_ids",[]):
                    echoed=receipt_sites(rid,parent)
                    if rows[rid]["args"].get("offset",0)!=count+len(echoes):raise ValueError("Invalid final readback offset")
                    echoes.extend((v["id"],v.get("residents")) for v in echoed)
                if len(echoes)!=len(expected) or dict(echoes)!=expected:raise ValueError("Final readback mismatch")
            parent=r["state_ref"];count=r["feature_count"]
        if head and final!=state["rounds"][head-1]["ledger"]:
            original=state["rounds"][head-1]["ledger"]
            key=next(k for k in sorted(set(final)|set(original)) if final.get(k)!=original.get(k))
            raise ValueError(f"{key}: head ledger differs from its snapshot")
        for key,e in load(folder/"numbers.json").items():
            rid=e["call_id"]
            if not re.fullmatch(r"[a-zA-Z0-9_-]+",rid) or rid not in logged:raise ValueError(f"{key}: unlogged receipt")
            path=e["source"].split(": ",1)[-1]
            if lookup(load(self.responses/(rid+".json")),path)!=e["value"]:raise ValueError(f"{key}: number source mismatch")
        return state
    def validate_saved(self,folder,slug):
        from jsonschema import validate
        state=self.validate(folder)
        meta=load(folder/"meta.json")
        validate([meta],load(ROOT/"schemas/utopia_index.schema.json"))
        head=state["head"]
        if not head or meta["slug"]!=slug or meta["rounds"]!=head or meta["head_state_ref"]!=state["rounds"][head-1]["state_ref"]:
            raise ValueError(f"{slug}: metadata differs from the accepted head")
    def save(self,name,slug=None,*,model="",version="",replace_existing=False):
        if not name.strip() or len(name)>100:raise ValueError("Choose a name of up to 100 characters")
        if not self.state()["head"]:raise ValueError("Accept a round before saving")
        normalized=unicodedata.normalize("NFKD",name).encode("ascii","ignore").decode().lower()
        base=valid_slug(slug if slug is not None else re.sub(r"[^a-z0-9]+","-",normalized)[:75].strip("-") or "utopia")
        candidate=base;i=2
        target=self.root/candidate
        old_meta=load(target/"meta.json") if replace_existing and slug and target.exists() else None
        while (self.root/candidate).exists() and old_meta is None:
            if slug:raise ValueError("Utopia slug already exists")
            suffix=f"-{i}"
            candidate=base[:80-len(suffix)].rstrip("-_")+suffix
            i+=1
        target=self.root/candidate
        with self.staging() as folder,self.staging() as rollback:
            if old_meta:shutil.copytree(target,rollback,dirs_exist_ok=True)
            shutil.copytree(self.draft,folder,dirs_exist_ok=True)
            state=self.state();head=state["head"]
            created=old_meta["created_utc"] if old_meta else datetime.now(timezone.utc).isoformat()
            meta=dict(name=name,slug=candidate,created_utc=created,rounds=head,
                      head_state_ref=state["rounds"][head-1]["state_ref"],data_version=version,planner_model=model)
            write(folder/"meta.json",meta)
            self.validate_saved(folder,candidate)
            self.replace(folder,target)
            try:write(self.root/"index.json",self.index())
            except OSError:
                if old_meta:self.replace(rollback,target)
                else:shutil.rmtree(target)
                raise
        return meta
    def load_named(self,slug):
        folder=self.root/valid_slug(slug)
        if not (folder/"meta.json").is_file():raise ValueError("Unknown utopia")
        self.validate_saved(folder,slug)
        with self.staging() as tmp:
            shutil.copytree(folder,tmp,dirs_exist_ok=True)
            (tmp/"meta.json").unlink(missing_ok=True)
            self.replace(tmp,self.draft)
        return self.state()
    def delete(self,slug):
        folder=self.root/valid_slug(slug)
        if not (folder/"meta.json").is_file():raise ValueError("Unknown utopia")
        with self.staging() as backup:
            os.replace(folder,backup)
            try:write(self.root/"index.json",self.index())
            except OSError:
                os.replace(backup,folder)
                raise
    def reset(self):
        with self.staging() as tmp:self.replace(tmp,self.draft)
        return self.state()
