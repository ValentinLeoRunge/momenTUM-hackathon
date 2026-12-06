"""Design, grade and publish a round without changing the accepted head on failure."""
import asyncio
import math
import shutil
from shapely.geometry import shape
from jsonschema import validate
from .files import ROOT,BASE,FIXTURES,load,write
from .cache import batches, load_cache
from .feedback import build_feedback,issue_catalog
from .geometry import resolve_geometry
from .geoio import boundary,metric
from .ledger import allocate,baseline,factor,grade_snapshot
from .planner import propose
from .tokens import validate_text
from .utopia_build import build_variant

NUMBERS=load(BASE/"numbers.json")
HAZARDS=tuple(k.split(".")[1] for k in NUMBERS if k.endswith(".residents_in_zone"))
COUNTING={h for h in HAZARDS if NUMBERS.get(f"hazard.{h}.counts",{}).get("value")}
REF=NUMBERS["city.boundary_ref"]["value"]
SCHEMA=load(ROOT/"schemas/request.schema.json")
BUFFER=1e-2

def properties(f):
    return f["properties"]

def exposed(ledger,h):
    return ledger[f"hazard.{h}.residents_in_zone"]["value"]

def energy_key(p):
    return "wind_speed_100m" if "wind" in p["addresses"] or "wind" in p["type"].lower() else "solar_pvout"

def effect(itr):
    return itr["effect_class"]

def feature_overlap(a,b):
    return metric(a.intersection(b)).area>BUFFER

def active_features(store):
    p=store.draft/"interventions.geojson"
    return load(p)["features"] if p.exists() else []

from .round_engine import local_proposal,plan_city_round

async def save_shapes(client,features,prior=None):
    ids=[]
    for batch in batches(features):
        args={"features":batch}
        if prior:args["append_to"]=prior
        result=(await client.call("save_shapes",args))[-1]
        prior=result["payload"]["ref"];ids.append(result["call_id"])
    return prior,ids

def score_feature(f):
    p=properties(f)
    keys=("type","effect_class","scored","round","intervention_id","residents","built_m2")
    return dict(f,properties={k:p[k] for k in keys if k in p})

async def measure(client,features,no):
    scored=[score_feature(f) for f in features if effect(properties(f))!="none"]
    if not scored:return {}
    ref,_=await save_shapes(client,scored)
    req=dict(sites_ref=ref,boundary_ref=REF)
    main=HAZARDS+("population","built_surface","land_cover")
    groups=[list(main)]
    if any(effect(properties(f))=="energy_site" for f in features):
        groups.append(["solar_pvout","wind_speed_100m"])
    pages=await asyncio.gather(*(client.call("read_sites",dict(req,layers=g)) for g in groups))
    data={}
    for group in pages:
        for doc in group:
            rid=doc["call_id"]
            for i,s in enumerate(doc["payload"]["sites"]):
                sid=s["id"];prefix=f"payload.sites.{i}"
                def value(raw,path):
                    return factor(raw,rid,prefix+"."+path,no) if type(raw) in (int,float) and math.isfinite(raw) else None
                row=data.setdefault(sid,{"hazards":{},"receipts":[],"outside":False})
                row["receipts"].append(rid)
                row["outside"] |= s.get("outside_boundary") is not False
                row["area"]=value(s.get("area_m2"),"area_m2")
                for key in ("population","built_surface","solar_pvout","wind_speed_100m"):
                    v=value((s.get("values",{}).get(key) or {}).get("mean"),f"values.{key}.mean")
                    if v:row[key]=v
                cover=(s.get("values",{}).get("land_cover") or {}).get("shares") or {}
                if cover:row["cover"]=cover
                for h,e in s.get("exposure",{}).items():
                    if not e.get("modelled"):continue
                    row["hazards"][h]={"people":value(e.get("residents_in_zone"),f"exposure.{h}.residents_in_zone"),"share":value(e.get("zone_share"),f"exposure.{h}.zone_share")}
    if set(data)!={f["id"] for f in scored}:raise ValueError("PangeAI omitted a draft site")
    return data

def assign_housing(features,measurements,req,previous):
    clear=[measurements[f["id"]] for f in features if effect(properties(f))=="relocate_out"]
    houses=[f for f in features if effect(properties(f))=="house"]
    moved=math.fsum(m["population"]["value"] for m in clear)
    relocated=previous.get("population.relocated",{"value":0})["value"]
    limit=req["constraints"]["max_relocated_share"]
    if limit is not None and moved+relocated>limit*NUMBERS["city.residents_2025"]["value"]+1e-6:
        raise ValueError("Relocation exceeds the user’s limit")
    if moved and not houses or houses and moved<=0:raise ValueError("Everyone stays: pair a populated clearance with housing")
    from .candidates import footprint_ratio
    ratio=footprint_ratio() if houses else 0
    caps=[properties(f)["capacity"] for f in houses]
    shares=[properties(f).get("residents_share") for f in houses]
    if any(s is not None for s in shares) and any(s is None for s in shares):
        raise ValueError("Give a residents_share for every housing site or omit all shares")
    weights=shares if shares and shares[0] is not None else caps
    for f,placed in zip(houses,allocate(moved,weights,caps)):
        p=properties(f);m=measurements[f["id"]]
        if placed<=0:raise ValueError("Remove housing with no residents allocated")
        p.update(residents=placed,built_m2=placed*ratio,zone_shares={h:v["share"]["value"] for h,v in m["hazards"].items() if v["share"]})
    return clear,houses,moved

def grade(features,measurements,plan,req,previous,no):
    for f in features:
        p=properties(f);c=effect(p)
        if c=="none":continue
        m=measurements[f["id"]]
        if m["outside"]:raise ValueError(f"Inside boundary: PangeAI flagged {f['id']}")
        if c in ("house","relocate_out"):
            if any(not m["hazards"].get(h,{}).get("share" if c=="house" else "people") for h in HAZARDS):
                raise ValueError(f"Missing hazard exposure for {f['id']}")
            if c=="relocate_out" and not m.get("population"):
                raise ValueError(f"Missing population for {f['id']}")
        if c=="green":
            if not m.get("built_surface") or m["built_surface"]["value"]>1:
                raise ValueError("A green conversion must be on unbuilt land")
            cover=m.get("cover",{})
            if not cover or any(share>1e-6 and ("water" in label.lower() or any(x in label.lower() for x in ("tree","shrub","grass","mangrove","cropland","wetland","moss"))) for label,share in cover.items()):
                raise ValueError("Green conversion must add land that is neither water nor already vegetated")
        if c=="energy_site" and energy_key(p) not in m:
            raise ValueError("The energy resource is not measured on this site")
    clear,houses,moved=assign_housing(features,measurements,req,previous)
    allowed={(f"r{no}-"+r["intervention_id"],r["hazard"]) for r in plan["accepted_risks"]}
    for f in houses:
        for h in COUNTING:
            if properties(f)["zone_shares"][h]>=.5 and (f["id"],h) not in allowed:
                raise ValueError(f"Safe housing: {f['id']} exceeds the {h} zone threshold")
    snap=grade_snapshot(previous,features,measurements,no)
    from .ledger import term,metric as ledger_metric
    snap["population.relocated"]=ledger_metric(previous.get("population.relocated",{"terms":[]})["terms"]+[term(1,m["population"]) for m in clear],"people")
    snap["delta.population.relocated"]=ledger_metric([term(1,m["population"]) for m in clear],"people")
    if not math.isclose(moved,math.fsum(properties(f)["residents"] for f in houses),abs_tol=1e-6):
        raise ValueError("Everyone stays: allocation does not balance")
    if NUMBERS["city.residents_2025"]["value"]<100000:raise ValueError("The population lock failed")
    if any(exposed(snap,h)<-1e-6 for h in HAZARDS):raise ValueError("Exposures cannot be negative")
    for h in COUNTING:
        if exposed(snap,h)>exposed(previous,h)+1e-6:raise ValueError(f"No worse: {h} exposure would rise")
    if req["goal"]=="quality" and any(exposed(snap,h)>exposed(previous,h)+1e-6 for h in HAZARDS):
        raise ValueError("A quality round would raise hazard exposure")
    issue=req["issue"];design_only=all(effect(properties(f))=="none" for f in features)
    if design_only and plan["reply"]["approach"]!="unscored_only":
        raise ValueError("An unscored answer must disclose that counts stay the same")
    if not design_only:
        if req["goal"]=="safety":
            hazard="liquefaction" if issue=="quake_pga" else issue
            relevant=[hazard] if hazard in HAZARDS else list(COUNTING)
            if not any(exposed(previous,h)-exposed(snap,h)>1e-6 for h in relevant):raise ValueError("Goal: measured safety does not improve")
        elif issue=="green" and snap.get("delta.green_area",{"value":0})["value"]<=0:
            raise ValueError("Goal: no additional area becomes green")
        elif issue in ("solar","wind"):
            layer="solar_pvout" if issue=="solar" else "wind_speed_100m"
            comparison=NUMBERS["info."+layer+"_mean"]["value"]
            if not any(k.endswith("."+layer) and k.startswith("energy.") and k not in previous and v["value"]>comparison for k,v in snap.items()):
                raise ValueError("Goal: no site has a resource above the measured city mean")
    names=("everyone_stays","inside","geometry","safe_housing","no_worse","goal_met","challenge")
    receipts=sorted({rid for m in measurements.values() for rid in m["receipts"]})
    locks=[dict(lock=k,status="pass",detail="Toolkit and ledger checks passed",call_ids=receipts) for k in names]
    return snap,locks

def rebuild(folder,state,features,ledger,issues,numbers):
    build_variant(folder,features)
    write(folder/"state.json",state)
    write(folder/"ledger.json",ledger)
    write(folder/"issues.json",issues)
    write(folder/"numbers.json",numbers)
    write(folder/"diff.json",{k:{"original":v["value"],"utopia":ledger[k]["value"],"ledger_key":k} for k,v in baseline().items() if k in ledger})

async def run_round(store,client,req,stage,*,planner_mode="live",analyst=False,context_override=None):
    validate(req,SCHEMA)
    with store.lease():
        state=store.state();existing=active_features(store);no=state["head"]+1
        previous=state["rounds"][no-2]["ledger"] if no>1 else baseline()
        if context_override:
            cache,blocks,candidates,city,issues=context_override
        else:
            from .candidates import suggest
            cache=load_cache()
            blocks=load(ROOT/"data/derived/blocks.geojson")["features"]
            from .feedback import topic
            candidates=suggest(used_features=existing,issue=topic(req));city=boundary();issues=issue_catalog()
        headlines=[]
        for r in state["rounds"][:state["head"]]:
            rd=store.draft/"rounds"/str(r["round"])/"reasoning.json"
            if rd.exists():headlines.append(load(rd)["reply"]["headline"])
        async def verify(features,plan):
            from .feedback import stamp_measurements
            stage("grading")
            measures=await measure(client,features,no)
            stage("ledger")
            snapshot,locks=grade(features,measures,plan,req,previous,no)
            stamp_measurements(features,measures)
            stage("locks")
            return measures,snapshot,locks
        outcome=await plan_city_round(client,req,state,existing,previous,NUMBERS,
            (cache,blocks,candidates,city,issues),headlines=headlines,analyst=analyst,store=store,stage=stage,
            planner_mode=planner_mode,grade=verify)
        reasoning=outcome["reasoning"]
        if outcome["status"]=="failed":
            from uuid import uuid4
            write(store.work/"failed"/uuid4().hex/"rounds"/str(no)/"reasoning.json",reasoning)
            raise ValueError("Round rejected. "+" | ".join(a["violations"][0] for a in reasoning["attempts"]))
        features=outcome["features"];measures,snapshot,locks=outcome["grading"]
        feedback=outcome["feedback"]
        stage("save_state")
        prior=state["rounds"][no-2]["state_ref"] if no>1 else None
        ref,receipts=await save_shapes(client,[score_feature(f) for f in features],prior)
        if any(effect(properties(f))=="house" for f in features):
            count=state["rounds"][no-2]["feature_count"] if no>1 else 0
            results=await client.call("read_sites",dict(sites_ref=ref,layers=["population"],offset=count))
            echoed={s["id"]:s.get("residents") for p in results for s in p["payload"]["sites"]}
            for f in features:
                p=properties(f)
                if effect(p)=="house" and echoed.get(f["id"])!=p["residents"]:raise ValueError("Saved housing allocation did not echo correctly")
        active=state["rounds"][:no-1]
        record=dict(round=no,request=req,state_ref=ref,save_call_ids=receipts,feature_count=len(existing)+len(features),
                    ledger=snapshot,analysis_ids=outcome["analysis_ids"],status="accepted")
        state={"head":no,"rounds":active+[record]}
        stage("build")
        with store.staging() as folder:
            for r in active:
                src=store.draft/"rounds"/str(r["round"])
                shutil.copytree(src,folder/"rounds"/src.name)
            rd=folder/"rounds"/str(no)
            write(rd/"request.json",req)
            write(rd/"feedback.json",feedback)
            reasoning["locks"]=locks
            write(rd/"reasoning.json",reasoning)
            prior_numbers=load(store.draft/"numbers.json") if (store.draft/"numbers.json").exists() else {}
            numeric=dict(prior_numbers)
            for site,m in measures.items():
                for k in ("area","population","built_surface","solar_pvout","wind_speed_100m"):
                    if k in m:
                        f=m[k]
                        numeric[f"site.{site}.{k}"]=dict(value=f["value"],call_id=f["call_id"],source="read_sites: "+f["source_path"],unit={"area":"m²","population":"people","built_surface":"m²","solar_pvout":"kWh/kWp/day","wind_speed_100m":"m/s"}[k])
            await asyncio.to_thread(rebuild,folder,state,existing+features,snapshot,issues,numeric)
            store.validate(folder)
            store.replace(folder,store.draft)
        return record

def undo(store):
    state=store.state()
    if not state["head"]:return state
    head=state["head"]-1;state["head"]=head
    features=[f for f in active_features(store) if properties(f)["round"]<=head]
    with store.staging() as folder:
        shutil.copytree(store.draft/"rounds",folder/"rounds")
        issues=load(store.draft/"issues.json")
        snap=state["rounds"][head-1]["ledger"] if head else baseline()
        keys=load(store.draft/"numbers.json")
        numeric={k:v for k,v in keys.items() if not k.startswith("site.r") or int(k.split(".")[1][1:].split("-",1)[0])<=head}
        rebuild(folder,state,features,snap,issues,numeric)
        store.validate(folder);store.replace(folder,store.draft)
    return state
