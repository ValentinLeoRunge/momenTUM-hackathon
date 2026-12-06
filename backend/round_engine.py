"""Propose and validate one design. Only a caller that grades it may advance head."""
import math
from jsonschema import validate, ValidationError
from shapely.geometry import shape
from .files import BASE, ROOT, load
from .geometry import resolve_geometry
from .geoio import metric
from .planner import propose, SCHEMA as PROPOSAL
from .tokens import validate_text

REQUEST = load(ROOT/"schemas/request.schema.json")
AUTHOR = "Planner (AI-written)"
# Screened density reflects today's typical low-rise fabric. Taller housing on the same
# land holds proportionally more residents (design assumption, see docs/decisions.md).
REFERENCE_HEIGHT_M = 12
MAX_FLOOR_FACTOR = 5

# Replies are read by residents. Longer text goes back to the planner for a shorter repair.
WORD_LIMITS = {"headline": 12, "explanation": 75, "limits": 40, "type": 8, "rationale": 40}

def check_length(field, text):
    words = len(text.split())
    if words > WORD_LIMITS[field]:
        raise ValueError(f"{field} has {words} words; keep it to {WORD_LIMITS[field]} plain words")

def floor_factor(height_m):
    return min(MAX_FLOOR_FACTOR, max(1., height_m / REFERENCE_HEIGHT_M))

def planner_context(req, issue, feedback, candidates, cache, previous, numbers, headlines, allowed=None):
    from .round_analyst import planner_ideas
    cards=planner_ideas(feedback["findings"])
    sites=[{"id":f["id"],**{k:v for k,v in f["properties"].items() if k in ("kind","capacity","zone_shares","centroid","built_m2_per_resident","accepted_risks_required","hazard","resource","basis","urban_distance_m","score")}} for f in candidates]
    columns=["population.mean","greenness.mean","slope.mean"]+sorted({
        k for block in cache["blocks"].values() for k in block["metrics"] if k.endswith(".zone_share")
    })
    blocks={"columns":["id","centroid",*columns],"rows":[
        [bid,b.get("centroid"),*[b["metrics"].get(k,{}).get("value") for k in columns]]
        for bid,b in sorted(cache["blocks"].items()) if allowed is None or bid in allowed]}
    return {"request":req,"issue":issue,"findings":cards,"candidates":sites,"block_index":blocks,
            "ledger":{k:v["value"] for k,v in previous.items()},"evidence_keys":sorted(numbers),
            "earlier_headlines":headlines,"suggested_capacity_design_input":sum(s.get("capacity",0) for s in sites if s["kind"]=="housing"),
            "housing_rules":{"capacity_quoted_at_height_m":REFERENCE_HEIGHT_M,"capacity_multiplier":"height_m / "+str(REFERENCE_HEIGHT_M),
                             "max_multiplier":MAX_FLOOR_FACTOR,"height_m_range":[6,60]},
            "text_limits_words":WORD_LIMITS}

def raster_screen(g):
    """Area-weighted exposure to occupied land on the same grid as the C3 candidates."""
    from .candidates import source_data,housing_density
    from .geoio import boundary
    from shapely.geometry import box
    import numpy as np
    bands,tx=source_data()
    pop=bands["population"];built=bands["built_surface"]
    x0,y0,x1,y1=g.bounds
    c0,r0=(~tx)*(x0,y1);c1,r1=(~tx)*(x1,y0)
    residents=footprint=covered=0.
    for r in range(max(0,math.floor(r0)),min(pop.shape[0],math.ceil(r1))):
        for c in range(max(0,math.floor(c0)),min(pop.shape[1],math.ceil(c1))):
            if not np.isfinite(pop[r,c]) or not np.isfinite(built[r,c]):continue
            west,north=tx*(c,r);east,south=tx*(c+1,r+1)
            cell=box(west,south,east,north)
            overlap=g.intersection(cell).area
            residents+=pop[r,c]*overlap/cell.area
            footprint+=built[r,c]*overlap/cell.area
            covered+=overlap
    if covered<g.area*.999:raise ValueError("Site lacks complete local grid coverage")
    density=housing_density(bands,tx,boundary())
    return {"population":float(residents),"built_m2":float(footprint),"capacity":max(0,metric(g).area*density-residents)}

def local_proposal(plan,number,previous,existing,candidates,blocks,city,feedback,*,numbers=None,screen=raster_screen):
    validate(plan,PROPOSAL)
    numbers=load(BASE/"numbers.json") if numbers is None else numbers
    findings={f["id"]:f for f in feedback["findings"]}
    keys={"n":numbers,"l":previous,"f":{f"{i}.{k}" for i,f in findings.items() if f["source"]=="toolkit" for k in f["metrics"]}}
    for field in ("headline","explanation","limits"):
        validate_text(plan["reply"][field],keys);check_length(field,plan["reply"][field])
    if not plan["interventions"]:raise ValueError("The proposal has no interventions")
    index={f["id"]:f["properties"] for f in candidates}
    features=[];ids=set();moved=capacity=0.
    for change in plan["interventions"]:
        ident=change["id"]
        if not ident.strip() or ident in ids:raise ValueError("Intervention IDs must be distinct")
        ids.add(ident)
        validate_text(change["type"],keys)
        validate_text(change["rationale"],keys)
        check_length("type",change["type"]);check_length("rationale",change["rationale"])
        if not change["answers_findings"] or set(change["answers_findings"])-findings.keys():
            raise ValueError(f"{ident} must answer an existing finding")
        source=change["geometry"];refs=source["ids"] or []
        if len(set(refs))!=len(refs):raise ValueError("Duplicate site reference")
        geom=resolve_geometry(source,candidates,blocks,city);g=shape(geom)
        category=change["effect_class"]
        sid=f"r{number}-{ident}"
        p={**change,"intervention_id":sid,"round":number,"scored":category in ("house","relocate_out","green"),
           "geometry_source":source,"block_ids":refs if source["source"]=="blocks" else []}
        del p["geometry"]
        if category=="house" and source["source"]=="candidate" and any(index[i]["kind"]!="housing" for i in refs):
            raise ValueError("A house must use a housing candidate")
        if category!="none":
            for f in [*existing,*features]:
                if f["properties"]["effect_class"]=="none":continue
                intersection=g.intersection(shape(f["geometry"]))
                if intersection.is_empty or metric(intersection).area<=.01:continue
                # Green may reuse land fully cleared in an earlier accepted round.
                if category=="green" and f in existing and f["properties"]["effect_class"]=="relocate_out":continue
                raise ValueError(f"{ident} overlaps {f['id']}")
        if category=="house":
            if not change["height_m"] or change["height_m"]<=0:raise ValueError("Housing needs positive height")
            p["height_m"]=min(60,max(6,change["height_m"]))
            share=change["residents_share"]
            if share is not None and not 0<share<=1:raise ValueError("Invalid residents_share")
            factor=p["floor_factor"]=floor_factor(p["height_m"])
            if source["source"]=="candidate":
                # Capacity at reference height plus existing residents is the gross design capacity.
                p["capacity"]=sum((index[i]["capacity"]+index[i].get("existing_residents",0))*factor
                                  -index[i].get("existing_residents",0) for i in refs)
            else:
                screened=screen(g)
                p["capacity"]=(screened["capacity"]+screened["population"])*factor-screened["population"]
            if p["capacity"]<=0:raise ValueError("No housing capacity")
            capacity+=p["capacity"]
        elif category=="relocate_out":
            p["grid_residents"]=screen(g)["population"]
            moved+=p["grid_residents"]
        elif category=="green":
            remaining=g
            for f in existing:
                if f["properties"]["effect_class"]=="relocate_out":remaining=remaining.difference(shape(f["geometry"]))
            if not remaining.is_empty and screen(remaining)["built_m2"]>1:raise ValueError("Green site contains existing buildings")
        features.append(dict(type="Feature",id=sid,geometry=geom,properties=p))
    if capacity+1e-6<moved:raise ValueError("Insufficient housing capacity for the estimated residents moved")
    if capacity and not moved:raise ValueError("Housing must be paired with populated clearance")
    for risk in plan["accepted_risks"]:
        if risk["intervention_id"] not in ids or f"hazard.{risk['hazard']}.residents_in_zone" not in numbers or not risk["reason"].strip():
            raise ValueError("Accepted risk needs a known site, hazard and reason")
        validate_text(risk["reason"],keys)
    return features

async def design_round(ctx,number,check,*,mode=None,fixtures=None,grade=None,stage=lambda *args:None):
    """Share the two-repair limit with the caller's optional grading callback."""
    validate(ctx["request"],REQUEST)
    attempts=[];audit=[];ctx=dict(ctx)
    for attempt in range(1,4):
        plan=None
        try:
            stage("planner")
            plan=await propose(ctx,number,attempt,mode=mode,fixture=fixtures,audit=audit)
            stage("local_checks")
            features=check(plan)
            result=await grade(features,plan) if grade else None
        except (ValueError,KeyError,TypeError,ValidationError) as exc:
            attempts.append({"proposal":plan,"violations":[str(exc)],"locks":getattr(exc,"locks",[])})
            ctx["repair"]={"prior_proposal":plan,"violation":str(exc)}
            if attempt<3:stage("repair",str(exc))
            continue
        attempts.append({"proposal":plan,"violations":[]})
        return {"status":"accepted" if grade else "validated","features":features,"grading":result,
                "reasoning":{"author":AUTHOR,"request":ctx["request"],"findings":ctx["findings"],"attempts":attempts,
                "interventions":[dict(f["properties"],geometry=f["geometry"]) for f in features],
                "reply":plan["reply"],"accepted_risks":plan["accepted_risks"],"planner_log":audit}}
    return {"status":"failed","reasoning":{"author":AUTHOR,"request":ctx["request"],"findings":ctx["findings"],
            "attempts":attempts,"planner_log":audit,"interventions":[],"reply":None}}

async def plan_city_round(client, req, state, existing, previous, numbers, city_data, *,
                          headlines=(), analyst=False, store=None, stage=lambda *args:None,
                          planner_mode=None, fixtures=None, grade=None, screen=raster_screen):
    """Run C4 against C3's snapshot. A grading callback can spend the same repair budget."""
    from .feedback import prepare_feedback
    from .round_analyst import with_analyst
    validate(req,REQUEST)
    cache,blocks,candidates,city,issues=city_data
    from .geoio import inside_design_area
    # The planner and the feedback only see blocks inside the rendered design area.
    allowed={f["id"] for f in blocks if inside_design_area(shape(f["geometry"]),shape(city) if isinstance(city,dict) else city)}
    issue=next((x for x in issues if x["id"]==req["issue"]),None)
    async def feedback_step():
        nonlocal cache
        stage("feedback")
        cache,feedback=await prepare_feedback(client,req,state,existing,cache,candidates,numbers,blocks,issue=issue,allowed=allowed)
        return feedback
    feedback,analyses=await with_analyst(feedback_step,client=client,request=req,state=state,headlines=headlines,stage=stage,enabled=analyst,store=store)
    usable=[dict(f,geometry=cache["blocks"][f["id"]].get("remaining_geometry",f["geometry"])) for f in blocks if f["id"] in cache["blocks"]]
    ctx=planner_context(req,issue,feedback,candidates,cache,previous,numbers,list(headlines),allowed)
    no=state["head"]+1
    def check(plan):
        return local_proposal(plan,no,previous,existing,candidates,usable,city,feedback,numbers=numbers,screen=screen)
    outcome=await design_round(ctx,no,check,mode=planner_mode,fixtures=fixtures,grade=grade,stage=stage)
    outcome.update(feedback=feedback,analysis_ids=analyses)
    outcome["reasoning"]["findings"]=feedback["findings"]
    return outcome
