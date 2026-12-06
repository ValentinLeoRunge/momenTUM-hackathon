import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from shapely import from_wkt
from shapely.geometry import shape

from backend.tokens import validate_text

FIXTURES = Path("tests/fixtures")

def read(p):
    return json.loads(p.read_text())

def validator(name):
    schema = read(Path("schemas") / f"{name}.schema.json")
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)

@pytest.mark.parametrize("name,file", [
    ("request", "utopia/rounds/1/request.json"), ("feedback","feedback.json"),
    ("issues","issues.json"), ("proposal","proposals/valid_safety.json"),
    ("proposal","proposals/valid_quality.json"), ("proposal","proposals/valid_novel.json"),
    ("state","utopia/state.json"), ("ledger","utopia/ledger.json"), ("utopia_index","index.json"),
])
def test_contract(name,file):
    validator(name).validate(read(FIXTURES / file))

def test_request_requires_intent():
    req = read(FIXTURES / "utopia/rounds/1/request.json")
    req.update(issue=None,text=None)
    assert list(validator("request").iter_errors(req))
    req.update(text="Regreen the port.")
    validator("request").validate(req)
    req.update(text="x"*1001)
    assert [list(e.path) for e in validator("request").iter_errors(req)] == [["text"]]

def test_evidence_cannot_cross_namespaces():
    data=read(FIXTURES / "feedback.json")
    data["findings"][1]["metrics"]["exposed"]["call_id"]="fixture"
    assert [list(e.path) for e in validator("feedback").iter_errors(data)] == [["findings",1]]

def test_adversarial_proposals_are_semantic_counterexamples():
    def proposal(key):
        return read(FIXTURES / f"proposals/{key}.json")
    with pytest.raises(ValueError,match="source token"):
        validate_text(proposal("digits")["reply"]["headline"],{})
    def geometry(key):
        return from_wkt(proposal(key)["interventions"][1]["geometry"]["wkt"])
    assert not geometry("bad_wkt").is_valid
    assert not shape(read(FIXTURES / "boundary.geojson")["geometry"]).covers(geometry("outside"))
    intervention=proposal("mislabelled")["interventions"][1]
    sites={f["id"]: f for f in read(FIXTURES/"candidates.geojson")["features"]}
    assert intervention["effect_class"]=="house" and sites[intervention["geometry"]["ids"][0]]["properties"]["capacity"]==0

def test_lock_scenarios_are_isolated():
    for file in sorted((FIXTURES/"locks").glob("*.json")):
        scenario=read(file)
        g=scenario["grading"]
        failed={
            "everyone_stays":g["placed"]!=g["moved"],
            "inside":g["outside"], "geometry":g["overlap"],
            "safe_housing":g["house_zone_share"]>=.5 and not g["accepted_risks"],
            "no_worse":g["next_exposed"]>g["prior_exposed"],
            "goal_met":g["next_exposed"]>=g["prior_exposed"] if g["goal"]=="safety" else g["quality_after"]<=g["quality_before"],
            "challenge":g["city_residents"]<100000,
        }
        assert [k for k,v in failed.items() if v]==[scenario["expected"]]
