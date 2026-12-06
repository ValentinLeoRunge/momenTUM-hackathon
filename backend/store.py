"""Versioned city snapshots. All mutations share a nonblocking process lock."""
import contextlib
import fcntl
import math
import os
import re
import shutil
import tempfile
import unicodedata
from datetime import datetime,timezone
from pathlib import Path
from .files import ROOT,BASE,UTOPIAS,RESPONSES,load,write
from .ledger import verify_ledger

SLUG=re.compile(r"^[a-z0-9]+(?:[-_][a-z0-9]+)*$")
def valid_slug(slug):
    if not isinstance(slug,str) or len(slug)>80 or not SLUG.fullmatch(slug):raise ValueError("Invalid utopia name")
    return slug

class Store:
    def __init__(self,root=UTOPIAS,work=None,responses=RESPONSES):
        self.root=Path(root)
        self.work=Path(work or ROOT/"log/utopia-work")
        self.responses=Path(responses)
        self.root.mkdir(parents=True,exist_ok=True)
        self.work.mkdir(parents=True,exist_ok=True)
        self.draft=self.root/"_draft"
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
        logged={r["call_id"] for r in map(__import__("json").loads,(ROOT/"log/calls.jsonl").read_text().splitlines()) if r.get("call_id")} if self.responses==RESPONSES else None
        final=load(folder/"ledger.json")
        for i,r in enumerate(state["rounds"][:head],1):
            if r["round"]!=i or not r["state_ref"]:raise ValueError("Broken round chain")
            verify_ledger(r["ledger"],fs,self.responses,logged)
            if logged is not None and any(x not in logged for x in r["save_call_ids"]):raise ValueError("Missing state receipt")
        if head and final!=state["rounds"][head-1]["ledger"]:raise ValueError("Head ledger differs from its snapshot")
        verify_ledger(final,fs,self.responses,logged)
        for key,e in load(folder/"numbers.json").items():
            from .files import lookup
            rid=e["call_id"]
            if not re.fullmatch(r"[a-zA-Z0-9_-]+",rid) or logged is not None and rid not in logged:raise ValueError(f"{key}: unlogged receipt")
            path=e["source"].split(": ",1)[-1]
            if lookup(load(self.responses/(rid+".json")),path)!=e["value"]:raise ValueError(f"{key}: number source mismatch")
    def save(self,name,slug=None,*,model="",version=""):
        if not name.strip() or len(name)>100:raise ValueError("Choose a name of up to 100 characters")
        if not self.state()["head"]:raise ValueError("Accept a round before saving")
        base=valid_slug(slug or re.sub(r"[^a-z0-9]+","-",unicodedata.normalize("NFKD",name).encode("ascii","ignore").decode().lower()).strip("-") or "utopia")
        candidate=base;i=2
        while (self.root/candidate).exists():
            if slug:raise ValueError("Utopia slug already exists")
            candidate=f"{base}-{i}";i+=1
        self.validate(self.draft)
        with self.staging() as folder:
            shutil.copytree(self.draft,folder,dirs_exist_ok=True)
            state=self.state();head=state["head"]
            meta=dict(name=name,slug=candidate,created_utc=datetime.now(timezone.utc).isoformat(),rounds=head,
                      head_state_ref=state["rounds"][head-1]["state_ref"],data_version=version,planner_model=model)
            write(folder/"meta.json",meta)
            self.replace(folder,self.root/candidate)
        write(self.root/"index.json",self.index())
        return meta
    def load_named(self,slug):
        folder=self.root/valid_slug(slug)
        if not (folder/"meta.json").is_file():raise ValueError("Unknown utopia")
        self.validate(folder)
        with self.staging() as tmp:
            shutil.copytree(folder,tmp,dirs_exist_ok=True)
            (tmp/"meta.json").unlink(missing_ok=True)
            self.replace(tmp,self.draft)
        return self.state()
    def delete(self,slug):
        folder=self.root/valid_slug(slug)
        if not (folder/"meta.json").is_file():raise ValueError("Unknown utopia")
        shutil.rmtree(folder)
        write(self.root/"index.json",self.index())
    def reset(self):
        with self.staging() as tmp:self.replace(tmp,self.draft)
        return self.state()
