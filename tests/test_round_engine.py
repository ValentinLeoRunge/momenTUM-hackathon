import asyncio
import copy
import h3
import pytest
from shapely.geometry import shape
from backend.allocation import allocate
from backend.feedback import prepare_feedback
from backend.files import FIXTURES, load
from backend.geometry import resolve_geometry
from backend.round_engine import design_round, local_proposal

def data(name):
    return load(FIXTURES/name)

SITES=data("candidates.geojson")["features"]
BLOCKS=data("blocks.geojson")["features"]
CITY=shape(data("boundary.geojson")["geometry"])
FEEDBACK=data("feedback.json")
REQUEST=data("utopia/rounds/1/request.json")
CONTEXT={"request":REQUEST,"findings":FEEDBACK["findings"]}

def screen(g):
    pop=sum(b["properties"]["population"]*g.intersection(shape(b["geometry"])).area/shape(b["geometry"]).area for b in BLOCKS)
    return {"population":pop,"built_m2":pop,"capacity":100}

def check(plan):
    return local_proposal(plan,1,{},[],SITES,BLOCKS,CITY,FEEDBACK,screen=screen)

@pytest.mark.parametrize("name",["valid_safety","valid_quality","valid_novel"])
def test_valid_proposals(name):
    result=check(data("proposals/"+name+".json"))
    assert all(shape(f["geometry"]).is_valid and CITY.covers(shape(f["geometry"])) for f in result)

@pytest.mark.parametrize("name,reason",[("bad_wkt","Invalid WKT"),("digits","source token"),("mislabelled","housing candidate"),("outside","outside city")])
def test_fixtures_rejected_for_intended_reason(name,reason):
    with pytest.raises(ValueError,match=reason):check(data("proposals/"+name+".json"))

def test_all_sources_are_valid_and_deterministic():
    hex_id=h3.latlng_to_cell(-33.065,-71.615,10)
    for source,ids,wkt,width in [
        ("candidate",["site"],None,None),("blocks",["block_west"],None,None),("h3",[hex_id],None,None),
        ("wkt",None,shape(SITES[0]["geometry"]).wkt,None),
        ("line_buffer",None,"LINESTRING (-71.615 -33.061,-71.611 -33.060)",10)]:
        spec=dict(source=source,ids=ids,wkt=wkt,buffer_m=width)
        g=resolve_geometry(spec,SITES,BLOCKS,CITY)
        assert g==resolve_geometry(spec,SITES,BLOCKS,CITY)
        assert CITY.covers(shape(g)) and shape(g).is_valid

def test_allocation_is_exact_repeatable_and_within_capacity():
    for moved,weights,capacities in [(7,[1,1,1],[3,3,3]),(7.25,[4,1,1],[2,5,5]),(1.5,[1,1,1],[.5,.5,.5])]:
        a=allocate(moved,weights,capacities)
        assert sum(a)==moved and a==allocate(moved,weights,capacities)
        assert all(0<=p<=c for p,c in zip(a,capacities))
    with pytest.raises(ValueError,match="capacity"):allocate(101,[1],[100])

def test_grading_shares_repair_budget_with_local_checks():
    state={"head":0,"rounds":[]};before=copy.deepcopy(state);calls=[]
    async def grade(features,plan):
        calls.append(features)
        if len(calls)==1:raise ValueError("fixture grading violation")
        return "fixture receipt"
    result=asyncio.run(design_round(CONTEXT,1,check,mode="mock",fixtures=["digits","valid_safety","valid_safety"],grade=grade))
    assert result["status"]=="accepted" and len(calls)==2
    assert [bool(a["violations"]) for a in result["reasoning"]["attempts"]]==[True,True,False]
    assert len(result["reasoning"]["planner_log"])==3
    async def reject(*args):
        raise ValueError("fixture grading violation")
    result=asyncio.run(design_round(CONTEXT,1,check,mode="mock",fixtures=["valid_safety"],grade=reject))
    assert result["status"]=="failed" and not result.get("features")
    assert len(result["reasoning"]["attempts"])==3 and state==before

def test_unknown_finding_insufficient_housing_and_unbuilt_rule():
    proposal=data("proposals/valid_safety.json")
    proposal["interventions"][0]["answers_findings"]=["invented"]
    with pytest.raises(ValueError,match="existing finding"):check(proposal)
    proposal=data("proposals/valid_safety.json");proposal["interventions"].pop()
    with pytest.raises(ValueError,match="Insufficient housing"):check(proposal)
    proposal=data("proposals/valid_quality.json");proposal["interventions"][0]["geometry"]["ids"]=["clear"]
    with pytest.raises(ValueError,match="existing buildings"):check(proposal)

class NoCalls:
    async def call(self,*a,**k):
        pytest.fail("A cached request made a toolkit call")

def test_cached_round_excludes_cleared_site():
    m=dict(value=100,call_id="fixture-toolkit",source_path="fixture.exposed")
    cache={"blocks":{b["id"]:{"metrics":{"wildfire.residents_in_zone":m}} for b in BLOCKS},"layers":["wildfire"]}
    numbers={"hazard.wildfire.residents_in_zone":{"value":100,"unit":"people","call_id":"fixture-toolkit","source":"read_sites: fixture.exposed"}}
    state={"head":1,"rounds":[{}]};existing=[dict(BLOCKS[0],properties=dict(effect_class="relocate_out",round=1,block_ids=["block_west"]))]
    before=copy.deepcopy(state)
    subset,fb=asyncio.run(prepare_feedback(NoCalls(),REQUEST,state,existing,cache,SITES,numbers,BLOCKS))
    assert "block_west" not in subset["blocks"]
    assert "block_west" not in next(f for f in fb["findings"] if f["kind"]=="hotspot")["block_ids"]
    assert state==before and "block_west" in cache["blocks"]

def test_normal_round_entry_leaves_draft_untouched_after_failed_repairs(tmp_path,monkeypatch):
    from backend import rounds
    from backend.store import Store
    from backend import round_engine
    actual=round_engine.propose
    async def invalid(ctx,no,attempt,**kwargs):
        kwargs["fixture"]="digits"
        return await actual(ctx,no,attempt,**kwargs)
    monkeypatch.setattr(round_engine,"propose",invalid)
    store=Store(tmp_path/"cities",work=tmp_path/"work")
    cache={"layers":["wildfire"],"blocks":{b["id"]:{"metrics":{}} for b in BLOCKS}}
    supplied=(cache,BLOCKS,SITES,CITY,data("issues.json"))
    before=store.state()
    with pytest.raises(ValueError,match="source token"):
        asyncio.run(rounds.run_round(store,NoCalls(),REQUEST,lambda *args:None,
                                    planner_mode="mock",context_override=supplied))
    assert store.state()==before and not store.draft.exists()
    audit=load(next((store.work/"failed").glob("*/rounds/1/reasoning.json")))
    assert len(audit["attempts"])==len(audit["planner_log"])==3

def test_free_text_unknown_issue_and_population_filter():
    from backend.feedback import build_feedback
    metric=dict(value=.1,call_id="observation",source_path="payload.sites.0.values.greenness.mean")
    blocks={"empty":{"metrics":{"population.mean":{"value":0},"greenness.mean":metric}},
            "occupied":{"metrics":{"population.mean":{"value":10},"greenness.mean":metric}}}
    state={"head":0,"rounds":[]}
    cards=build_feedback(dict(REQUEST,issue=None,text="install community gardens",goal="quality"),state,[],{"blocks":blocks},[],{})["findings"]
    assert cards[0]["block_ids"]==["occupied"] and cards[0]["issue"] is None
    cards=build_feedback(dict(REQUEST,issue=None,text="add libraries"),state,[],{"blocks":blocks},[],{})["findings"]
    assert all(f["kind"]!="hotspot" for f in cards)
