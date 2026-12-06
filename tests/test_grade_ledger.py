import copy
import json
import shutil
import subprocess
import sys

import pytest
from jsonschema import validate
from shapely.affinity import translate
from shapely.geometry import mapping, shape

from backend import candidates, rounds
from backend.files import FIXTURES, ROOT, load, write
from backend.ledger import LockFailure, baseline, factor, verify_ledger
from backend.store import Store

WILDFIRE = "hazard.wildfire.residents_in_zone"
POP = "city.residents_2025"
SITES = {f["id"]: f for f in load(FIXTURES / "candidates.geojson")["features"]}
LOCKS = sorted((FIXTURES / "locks").glob("*.json"))


def proposal(name):
    return load(FIXTURES / "proposals" / (name + ".json"))


def request(goal="safety", issue="wildfire"):
    return {"goal": goal, "issue": issue, "text": "Protect the neighbourhood.",
            "constraints": {"max_relocated_share": None, "keep_historic_core": False}}


def city(pop=200000, exposed=200, folder=None):
    receipt = {"wildfire": exposed, "quake": pop, "population": pop}
    if folder:
        write(folder / "city.json", receipt)
    return baseline({key: {"value": receipt[path], "unit": "people", "call_id": "city",
                           "source": "check_city: " + path}
                     for key, path in [(WILDFIRE, "wildfire"), ("hazard.quake_pga.residents_in_zone", "quake"),
                                       (POP, "population")]})


def draft(plan, no=1, *, moved=100, capacity=100, wildfire_removed=100, wildfire_share=0, quake_share=0,
          area=100, dx=0, folder=None):
    features = []
    readings = {}
    for item in plan["interventions"]:
        geom = item["geometry"]
        site = SITES[geom["ids"][0] if geom["ids"] else "site"]
        ident = f"r{no}-{item['id']}"
        kind = item["effect_class"]
        p = {**item, "capacity": capacity, "round": no, "intervention_id": ident, "scored": kind != "none"}
        features.append({"id": ident, "type": "Feature", "properties": p,
                         "geometry": mapping(translate(shape(site["geometry"]), xoff=dx))})
        if kind == "none":
            continue
        rid = "read-" + ident
        data = {"population": moved, "built": 0, "area": area, "wildfire_people": wildfire_removed,
                "wildfire_share": wildfire_share, "quake_people": moved * quake_share, "quake_share": quake_share}
        if folder:
            write(folder / (rid + ".json"), data)
        def measured(key):
            return factor(data[key], rid, key, no)
        readings[ident] = {
            "population": measured("population"), "area": measured("area"), "built_surface": measured("built"),
            "hazards": {h: {"people": measured(source + "_people"), "share": measured(source + "_share")}
                        for h, source in [("wildfire", "wildfire"), ("quake_pga", "quake")]},
            "cover": {"bare": 1}, "outside": False, "receipts": [rid]}
    return features, readings


@pytest.fixture(autouse=True)
def measured_footprint(monkeypatch):
    monkeypatch.setattr(candidates, "footprint_ratio", lambda: 12)


@pytest.mark.parametrize("path", LOCKS, ids=lambda p: p.stem)
def test_production_grade_rejects_lock_fixture(path):
    fixture = load(path)
    plan, g = fixture["proposal"], fixture["grading"]
    no = 1
    prev = city(g["city_residents"], g["prior_exposed"])
    existing = []
    wildfire_removed = g["prior_exposed"] - g["next_exposed"]
    wildfire_share = 0
    if fixture["expected"] == "no_worse":
        # The quality fixture includes both a new park and a relocation budget.
        # First accept an improvement, then attempt to give back one resident.
        safety = proposal("valid_safety")
        original = city(g["city_residents"], g["prior_exposed"] + g["moved"])
        existing, first = draft(safety, dx=.03)
        prev, _ = rounds.grade(existing, first, safety, request(), original, 1)
        assert prev[WILDFIRE]["value"] == g["prior_exposed"] < g["next_exposed"] < original[WILDFIRE]["value"]
        plan["interventions"] += safety["interventions"]
        no = 2
        wildfire_removed = 0
        wildfire_share = (g["next_exposed"] - g["prior_exposed"]) / g["placed"]
    fs, m = draft(plan, no, moved=g["moved"], capacity=g["placed"], wildfire_removed=wildfire_removed,
                  wildfire_share=wildfire_share, quake_share=g["house_zone_share"],
                  area=g["quality_after"] - g["quality_before"])
    if g["overlap"]:
        fs[1]["geometry"] = fs[0]["geometry"]
    if g["outside"]:
        m[fs[1]["id"]]["outside"] = True
    goal = request(g["goal"], "wildfire" if g["goal"] == "safety" else "green")
    with pytest.raises(LockFailure) as caught:
        rounds.grade(fs, m, plan, goal, prev, no, existing=existing)
    failures = [r for r in caught.value.locks if r["status"] == "fail"]
    assert [r["lock"] for r in failures] == [fixture["expected"]]
    assert failures[0]["detail"]
    if fixture["expected"] != "geometry":
        assert failures[0]["call_ids"]


def test_receipts_recompute_two_rounds_and_housing_risk(tmp_path):
    prev = city(exposed=10020, folder=tmp_path)
    plan = proposal("valid_safety")
    plan["accepted_risks"] = [dict(intervention_id="homes", hazard="quake_pga", reason="The whole plateau shakes.")]
    fs, m = draft(plan, quake_share=1, moved=75.5, capacity=80, wildfire_removed=75.5, folder=tmp_path)
    first, locks = rounds.grade(fs, m, plan, request(), prev, 1)
    assert len(locks) == 7 and all(r["status"] == "pass" for r in locks)
    assert "whole plateau" in next(r["detail"] for r in locks if r["lock"] == "safe_housing")
    assert first["delta.hazard.wildfire.counts"]["value"] == -1
    assert first["hazard.wildfire.share"]["value"] == (10020-75.5)/200000
    assert first["hazard.quake_pga.residents_in_zone"]["terms"][-1]["factors"][1]["value"] == 1
    second_fs, second_m = draft(plan, 2, moved=24.5, wildfire_removed=24.5, dx=.03, folder=tmp_path)
    second, _ = rounds.grade(second_fs, second_m, plan, request(), first, 2, existing=fs)
    for snap, active, residents in [(first, fs, 75.5), (second, fs+second_fs, 100)]:
        validate(snap, load(ROOT / "schemas/ledger.schema.json"))
        verify_ledger(snap, active, tmp_path, {p.stem for p in tmp_path.glob("*.json")})
        assert snap["population.placed"]["value"] == snap["population.relocated"]["value"] == residents
        assert snap[POP]["value"] == prev[POP]["value"]
    assert second["delta." + WILDFIRE]["value"] == -24.5
    for key in [WILDFIRE, "hazard.wildfire.share", "delta.hazard.wildfire.counts"]:
        tampered = copy.deepcopy(second)
        tampered[key]["value"] += .001
        with pytest.raises(ValueError, match=key):
            verify_ledger(tampered, fs + second_fs, tmp_path)


def test_only_a_reasoned_site_specific_risk_can_pass():
    plan = proposal("valid_safety")
    for risk in [dict(intervention_id="homes", hazard="quake_pga", reason="  "),
                 dict(intervention_id="move", hazard="quake_pga", reason="Citywide shaking.")]:
        plan["accepted_risks"] = [risk]
        fs, m = draft(plan, quake_share=.5)
        with pytest.raises(LockFailure, match="safe_housing"):
            rounds.grade(fs, m, plan, request(), city(), 1)


def test_cleared_green_reuse_and_double_counting():
    safety = proposal("valid_safety")
    existing, m = draft(safety)
    first, _ = rounds.grade(existing, m, safety, request(), city(), 1)
    green = proposal("valid_quality")
    fs, m = draft(green, 2)
    fs[0]["geometry"] = existing[0]["geometry"]
    ident = fs[0]["id"]
    m[ident]["built_surface"]["value"] = 10
    quality = request("quality", "green")
    with pytest.raises(LockFailure, match="prior clearance"):
        rounds.grade(fs, m, green, quality, first, 2)
    second, _ = rounds.grade(fs, m, green, quality, first, 2, existing=existing)
    assert second["delta.green_area"]["value"] == 100
    with pytest.raises(LockFailure, match="geometry"):
        rounds.grade(fs, m, green, quality, second, 3, existing=existing+fs)
    m[ident]["cover"] = {"water": .5, "bare": .5}
    with pytest.raises(LockFailure, match="land cover"):
        rounds.grade(fs, m, green, quality, first, 2, existing=existing)


def test_goal_requires_requested_metric_or_explicit_unscored_result():
    prev = city()
    plan = proposal("valid_novel")
    fs, m = draft(plan)
    req = request("quality", "nature_access")
    snap, _ = rounds.grade(fs, m, plan, req, prev, 1)
    assert all(not v["value"] for k, v in snap.items() if k.startswith("delta."))
    with pytest.raises(LockFailure, match="scored issue requires"):
        rounds.grade(fs, m, plan, request("quality", "green"), prev, 1)
    plan["reply"]["limits"] = "Access improves."
    with pytest.raises(LockFailure, match="explicitly disclose"):
        rounds.grade(fs, m, plan, req, prev, 1)
    unrelated = proposal("valid_quality")
    fs, m = draft(unrelated)
    with pytest.raises(LockFailure, match="no scored metric"):
        rounds.grade(fs, m, unrelated, req, prev, 1)


def test_cli_rejects_edited_ledger_and_undo_restores_prior_snapshot(tmp_path, monkeypatch):
    responses = tmp_path / "log/responses"
    responses.mkdir(parents=True)
    root = tmp_path / "twin/public/data/utopias"
    store = Store(root, tmp_path / "log/utopia-work", responses)
    shutil.copytree(FIXTURES / "utopia", store.draft)
    shutil.copy(FIXTURES / "pangeai/fixture-toolkit.json", responses)
    (responses.parent / "calls.jsonl").write_text("".join(
        json.dumps({"call_id": rid}) + "\n" for rid in ["fixture-toolkit", "fixture-save-1", "fixture-save-2"]))
    with store.lease():
        store.save("Fixture")
    args = [sys.executable, str(ROOT / "scripts/check_ledger.py"), "--workspace", str(tmp_path), "--utopia", "fixture"]
    result = subprocess.run(args, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    path = root / "fixture/ledger.json"
    altered = load(path)
    altered["green_area"]["value"] += 1
    write(path, altered)
    result = subprocess.run(args, capture_output=True, text=True)
    assert result.returncode == 1 and "green_area" in result.stderr
    before = store.state()["rounds"][0]["ledger"]
    def build(folder, features):
        write(folder / "interventions.geojson", {"type": "FeatureCollection", "features": features})
    monkeypatch.setattr(rounds, "build_variant", build)
    assert rounds.undo(store)["head"] == 1
    assert load(store.draft / "ledger.json") == before
