import asyncio
import copy
import json
import shutil

import pytest

from backend import candidates, rounds
from backend.files import FIXTURES, ROOT, load, write
from backend.pangeai import PangeAI
from backend.store import Store
from backend.utopia_build import build_variant


class Toolkit:
    def __init__(self):
        self.snapshots = {}
        self.calls = 0
        self.bad_echoes = 0

    async def __call__(self, tool, args):
        self.calls += 1
        if tool == "save_shapes":
            ref = f"ref-{self.calls}"
            prior = self.snapshots.get(args.get("append_to"), [])
            self.snapshots[ref] = prior + copy.deepcopy(args["features"])
            payload = {"ref": ref}
        else:
            assert tool == "read_sites" and args["boundary_ref"] == rounds.REF
            features = self.snapshots[args["sites_ref"]]
            offset = args.get("offset", 0)
            f = features[offset]
            p = f["properties"]
            kind = p["effect_class"]
            is_clear = kind == "relocate_out"
            values = {"population": {"mean": 25 if is_clear else 0},
                      "land_cover": {"shares": {"bare": 1}}, "greenness": {"mean": .2},
                      "built_surface": {"mean": 0}}
            exposure = {hazard: {"modelled": True,
                                 "residents_in_zone": 25 if is_clear and hazard in ("wildfire", "quake_pga") else 0,
                                 "zone_share": 1 if hazard == "quake_pga" else 0}
                        for hazard in rounds.HAZARDS}
            residents = p.get("residents")
            if p.get("built_m2") and args["layers"] == ["population"] and self.bad_echoes:
                residents += 1
                self.bad_echoes -= 1
            payload = {"sites": [{"id": f["id"], "outside_boundary": False, "area_m2": 20000,
                                   "residents": residents, "values": values, "exposure": exposure}],
                       "next_offset": offset+1 if offset+1 < len(features) else None}
        return {"ok": True, "call_id": f"fixture-{self.calls}", "payload": payload}


def test_two_rounds_keep_linear_state_and_undo(tmp_path, monkeypatch):
    toolkit = Toolkit()
    client = PangeAI(mode="live",root=tmp_path,transport=toolkit)
    store = Store(tmp_path / "utopias", responses=client.responses, work=tmp_path / "work")
    copy_baseline = tmp_path / "small-baseline"
    write(copy_baseline / "buildings.geojson", {"type": "FeatureCollection", "features": []})
    monkeypatch.setattr(rounds, "build_variant",
                        lambda folder, fs: build_variant(folder, fs, baseline_dir=copy_baseline))
    monkeypatch.setattr(candidates, "footprint_ratio", lambda: 12)
    client.responses.mkdir(parents=True)
    official = {entry["call_id"] for k, entry in rounds.NUMBERS.items()
                if k.endswith(".residents_in_zone") or k == "city.residents_2025"}
    for rid in official:
        shutil.copy(ROOT / "log/responses" / (rid + ".json"), client.responses)
    client.log.write_text("".join(json.dumps({"call_id": rid}) + "\n" for rid in official))

    async def planner(client, req, state, existing, previous, numbers, city_data, *, grade, **kwargs):
        seq = state["head"] + 1
        features = load(FIXTURES / "utopia/interventions.geojson")["features"][:2 if seq == 1 else 3]
        features = features if seq == 1 else features[2:]
        for f in features:
            f["id"] = f"r{seq}-{f['id']}"
            f["properties"].update(intervention_id=f["id"], round=seq)
        if seq == 1:
            features[0]["properties"].update(grid_residents=27, residents=999)
            features[1]["properties"].update(capacity=30, height_m=12)
            # Clearance carries a grid estimate only, even if a caller supplies a residents field.
            features[0]["properties"].pop("residents")
        plan = {"accepted_risks": [{"intervention_id": "homes", "hazard": "quake_pga", "reason": "Regional shaking"}],
                "reply": {"headline": "Review the sites"}}
        result = await grade(features, plan)
        return {"reasoning": {"interventions": [dict(f["properties"]) for f in features], "reply": plan["reply"]},
                "status": "accepted", "features": features, "grading": result, "feedback": {}, "analysis_ids": []}

    monkeypatch.setattr(rounds, "plan_city_round", planner)
    context = ({},[],[],None,[])
    def run(goal, issue):
        req = {"goal": goal, "issue": issue, "text": None,
               "constraints": {"max_relocated_share": None, "keep_historic_core": False}}
        return asyncio.run(rounds.run_round(store,client,req,lambda *_: None,context_override=context))

    toolkit.bad_echoes = 1
    first = run("safety", "wildfire")
    assert first["parent_ref"] is None and first["feature_count"] == 2
    draft = toolkit.snapshots[first["draft_ref"]]
    final = toolkit.snapshots[first["state_ref"]]
    assert draft[1]["properties"]["residents"] == 27
    assert final[1]["properties"]["residents"] == 25
    assert final[1]["properties"]["built_m2"] == 300
    assert all("residents" not in fs[0]["properties"] for fs in (draft, final))
    assert len(first["grade_call_ids"]) == 4 and len(first["echo_call_ids"]) == 2
    snapshot = {p.name: p.read_bytes() for p in store.draft.iterdir() if p.is_file() and p.name != "state.json"}
    second = run("quality", "green")
    assert second["parent_ref"] == first["state_ref"]
    assert second["feature_count"] == 3
    assert toolkit.snapshots[second["state_ref"]][:2] == final
    store.validate(store.draft)
    count = toolkit.calls
    with store.lease():
        state = rounds.undo(store)
    assert state["head"] == 1 and len(state["rounds"]) == 2 and toolkit.calls == count
    assert all((store.draft / name).read_bytes() == data for name, data in snapshot.items())


def test_publish_refuses_repeated_inconsistent_echo(tmp_path):
    features = load(FIXTURES / "utopia/interventions.geojson")["features"][:2]
    features[0]["properties"]["residents"] = 999
    features[1]["properties"].update(residents=25,built_m2=300)
    toolkit = Toolkit()
    toolkit.bad_echoes = 2
    client = PangeAI(mode="live",root=tmp_path,transport=toolkit)
    with pytest.raises(ValueError,match="final readback differs"):
        asyncio.run(rounds.publish_state(client,features,None,0))
    assert len(toolkit.snapshots) == 2
    assert all("residents" not in fs[0]["properties"] for fs in toolkit.snapshots.values())
