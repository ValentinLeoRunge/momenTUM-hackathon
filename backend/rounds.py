"""Design, grade and publish a round without changing the accepted head on failure."""
import asyncio
import math
import shutil
from shapely.geometry import shape
from jsonschema import validate
from .files import ROOT,BASE,load,write
from .cache import batches, load_cache
from .feedback import issue_catalog
from .geoio import design_area,metric
from .ledger import allocate,baseline,factor,grade_snapshot
from .round_engine import plan_city_round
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

async def save_shapes(client,features,prior=None,*,rerun=False):
    ids=[]
    for batch in batches(features):
        args={"features":batch}
        if prior:args["append_to"]=prior
        result=(await client.call("save_shapes",args,rerun=rerun))[-1]
        prior=result["payload"]["ref"];ids.append(result["call_id"])
    return prior,ids

async def publish_state(client,features,parent,offset):
    from .geometry import validate_city_features
    validate_city_features(features)
    final=[score_feature(f) for f in features]
    expected={f["id"]:properties(f).get("residents") for f in final}
    for retry in (False,True):
        ref,saves=await save_shapes(client,final,parent,rerun=retry)
        args={"sites_ref":ref,"boundary_ref":REF,"layers":["population"]}
        if offset:args["offset"]=offset
        pages=await client.call("read_sites",args,rerun=retry)
        echoed=[(s["id"],s.get("residents")) for page in pages for s in page["payload"]["sites"]]
        if len(echoed)==len(expected) and dict(echoed)==expected:
            return ref,saves,[page["call_id"] for page in pages]
    raise ValueError("PangeAI final readback differs from the allocated residents or feature IDs")

def site_factor_paths(measurement):
    factors=[v for v in measurement.values() if isinstance(v,dict) and "call_id" in v]
    factors.extend(v for e in measurement.get("hazards",{}).values() for v in e.values() if v)
    return {(v["call_id"],v["source_path"]) for v in factors}

def score_feature(f):
    p=properties(f)
    keys=["type","effect_class","scored","round","intervention_id","design_kind"]
    if p["effect_class"]=="house":keys+=["residents","built_m2"]
    return dict(f,properties={k:p[k] for k in keys if k in p})

def provisional_features(features):
    scored=[score_feature(f) for f in features if effect(properties(f))!="none"]
    houses=[f for f in features if effect(properties(f))=="house"]
    moved=math.fsum(properties(f)["grid_residents"] for f in features if effect(properties(f))=="relocate_out")
    capacities=[properties(f)["capacity"] for f in houses]
    if houses:
        provisional=dict(zip((f["id"] for f in houses),allocate(moved,capacities,capacities)))
        for site in scored:
            if site["id"] in provisional:site["properties"]["residents"]=provisional[site["id"]]
    return scored

async def measure(client,features,no,audit=None):
    scored=provisional_features(features)
    if not scored:return {}
    ref,ids=await save_shapes(client,scored)
    if audit is not None:audit.update(draft_ref=ref,draft_save_call_ids=ids)
    req=dict(sites_ref=ref,boundary_ref=REF)
    layers=list(HAZARDS)+["population","built_surface","land_cover","greenness"]
    if any(effect(properties(f))=="energy_site" for f in features):
        layers+=sorted({energy_key(properties(f)) for f in features if effect(properties(f))=="energy_site"})
    pages=await asyncio.gather(*(client.call("read_sites",dict(req,layers=layers[i:i+10])) for i in range(0,len(layers),10)))
    if audit is not None:audit["grade_call_ids"]=[p["call_id"] for series in pages for p in series]
    data={}
    expected={f["id"] for f in scored}
    for group in pages:
        observed=set()
        for doc in group:
            rid=doc["call_id"]
            for i,s in enumerate(doc["payload"]["sites"]):
                sid=s["id"]
                if sid in observed:raise ValueError("Duplicate site on draft pages")
                observed.add(sid)
                prefix=f"payload.sites.{i}"
                def value(raw,path):
                    return factor(raw,rid,prefix+"."+path,no) if type(raw) in (int,float) and math.isfinite(raw) else None
                row=data.setdefault(sid,{"hazards":{},"receipts":[],"outside":False})
                row["receipts"].append(rid)
                row["outside"] |= s.get("outside_boundary") is not False
                if "area" not in row and (area:=value(s.get("area_m2"),"area_m2")):
                    row["area"]=area
                for key in ("population","built_surface","greenness","solar_pvout","wind_speed_100m"):
                    v=value((s.get("values",{}).get(key) or {}).get("mean"),f"values.{key}.mean")
                    if v:row[key]=v
                cover=(s.get("values",{}).get("land_cover") or {}).get("shares") or {}
                if cover:row["cover"]=cover
                for h,e in s.get("exposure",{}).items():
                    if not e.get("modelled"):continue
                    row["hazards"].setdefault(h,{"people":value(e.get("residents_in_zone"),f"exposure.{h}.residents_in_zone"),"built":value(e.get("built_m2_in_zone"),f"exposure.{h}.built_m2_in_zone"),"share":value(e.get("zone_share"),f"exposure.{h}.zone_share")})
        if observed!=expected:raise ValueError("PangeAI omitted a draft site")
    return data

def assign_housing(features, measurements, req, previous):
    from .candidates import footprint_ratio

    clear = [measurements[f["id"]] for f in features if effect(properties(f)) == "relocate_out"]
    houses = [f for f in features if effect(properties(f)) == "house"]
    if any(not m.get("population") for m in clear):
        raise ValueError("Clearance lacks a measured population")
    moved = math.fsum(m["population"]["value"] for m in clear)
    relocated = previous.get("population.relocated", {"value": 0})["value"]
    limit = req["constraints"]["max_relocated_share"]
    if limit is not None and moved + relocated > limit * previous["city.residents_2025"]["value"] + 1e-6:
        raise ValueError("Relocation exceeds the requested cumulative limit")
    if bool(houses) != (moved > 0):
        raise ValueError("Pair populated clearance with enough housing for every resident")
    ratio = footprint_ratio() if houses else 0
    caps = [properties(f)["capacity"] for f in houses]
    shares = [properties(f).get("residents_share") for f in houses]
    if any(s is not None for s in shares) and any(s is None for s in shares):
        raise ValueError("Give a residents_share for every housing site or omit all shares")
    weights = shares if shares and shares[0] is not None else caps
    for f, placed in zip(houses, allocate(moved, weights, caps)):
        if placed <= 0:
            raise ValueError("Remove housing with no residents allocated")
        m = measurements[f["id"]]
        # Taller housing needs a proportionally smaller footprint per resident.
        footprint = placed * ratio / properties(f).get("floor_factor", 1)
        if footprint > metric(shape(f["geometry"])).area:
            raise ValueError(f"{f['id']} has insufficient land for the allocated footprint")
        properties(f).update(residents=placed, built_m2=footprint,
                             zone_shares={h: v["share"]["value"] for h, v in m["hazards"].items() if v["share"]})
    return clear, houses, moved


def grade(features, measurements, plan, req, previous, no, *, existing=()):
    import re
    from .feedback import topic
    from .ledger import LockFailure

    locks = []
    def check(name, passed, detail, receipts=()):
        locks.append(dict(lock=name, status="pass" if passed else "fail", detail=detail,
                          call_ids=sorted(set(receipts))))
        if not passed:
            raise LockFailure(locks)

    def sources(keys):
        return {f["call_id"] for key in keys for t in previous.get(key, {}).get("terms", [])
                for f in t["factors"] if f["call_id"]}

    def site_receipts(sites):
        return {rid for f in sites for rid in measurements.get(f["id"], {}).get("receipts", [])}

    # A new green use may reclaim land cleared in a previously accepted round.
    # A current housing or energy site still reserves that land.
    occupied = [(f, shape(f["geometry"]), True) for f in existing if effect(properties(f)) != "none"]
    clearances = [geom for f, geom, _ in occupied if effect(properties(f)) == "relocate_out"]
    fully_cleared = set()
    for f in features:
        g = shape(f["geometry"])
        kind = effect(properties(f))
        if g.is_empty or not g.is_valid or g.geom_type not in ("Polygon", "MultiPolygon"):
            check("geometry", False, f"{f['id']} has no valid polygon")
        if kind == "none":
            continue
        for old, geom, prior in occupied:
            if kind == "green" and prior and effect(properties(old)) == "relocate_out":
                continue
            if g.intersects(geom) and feature_overlap(g, geom):
                check("geometry", False, f"{f['id']} overlaps {old['id']}")
        occupied.append((f, g, False))
        if kind == "green" and clearances:
            remainder = g
            for cleared in clearances:
                remainder = remainder.difference(cleared)
            if remainder.is_empty or metric(remainder).area <= BUFFER:
                fully_cleared.add(f["id"])
    check("geometry", True, "Resolved polygons are valid and their land uses are compatible")

    measured = [f for f in features if effect(properties(f)) != "none"]
    receipts = site_receipts(measured)
    from .geometry import validate_city_features
    try:
        validate_city_features(features)
    except ValueError as exc:
        check("inside", False, str(exc), receipts)
    outside = [f["id"] for f in measured if measurements.get(f["id"], {}).get("outside") is not False]
    check("inside", not outside, "Outside or missing boundary check: " + ", ".join(outside)
          if outside else "Every footprint and rendered structure is inside both the fixed shown boundary and official city; measured sites also passed the toolkit boundary check", receipts)

    hazards = [k.split(".")[1] for k in previous if k.startswith("hazard.") and k.endswith(".residents_in_zone")]
    counting = [h for h in hazards if h in COUNTING]
    housing = [f for f in measured if effect(properties(f)) in ("relocate_out", "house")]
    budget_ids = sources(["city.residents_2025", "population.relocated", "population.placed"]) | site_receipts(housing)
    for f in measured:
        ident = f["id"]
        m = measurements[ident]
        kind = effect(properties(f))
        if kind in ("relocate_out", "house"):
            field = "people" if kind == "relocate_out" else "share"
            for hazard in hazards:
                v = m.get("hazards", {}).get(hazard, {}).get(field)
                if not v or v["value"] < 0 or field == "share" and v["value"] > 1:
                    check("safe_housing" if field == "share" else "no_worse", False,
                          f"{ident} lacks a valid {hazard} {field} reading", m["receipts"])
        elif kind in ("green", "energy_site"):
            if not m.get("area") or m["area"]["value"] <= 0:
                check("goal_met", False, f"{ident} lacks a positive measured area", m["receipts"])
            if kind == "green":
                if (ident not in fully_cleared and
                        (not m.get("built_surface") or m["built_surface"]["value"] >= 1)):
                    check("goal_met", False, f"{ident} has buildings outside a verified prior clearance", m["receipts"])
                cover = m.get("cover", {})
                if cover.get("water", 0) or cover.get("bare", 0) + cover.get("built-up", 0) < 1 - 1e-6:
                    check("goal_met", False, f"{ident} lacks convertible land cover", m["receipts"])
            elif not m.get(energy_key(properties(f))):
                check("goal_met", False, f"{ident} lacks a measured energy resource", m["receipts"])

    try:
        _, houses, _ = assign_housing(features, measurements, req, previous)
    except (KeyError, ValueError) as exc:
        check("everyone_stays", False, str(exc), budget_ids)
    snap = grade_snapshot(previous, features, measurements, no)
    placed = snap["population.placed"]["value"]
    moved = snap["population.relocated"]["value"]
    check("everyone_stays", abs(placed - moved) <= 1e-6,
          f"Across accepted rounds and this proposal, {placed:g} placed and {moved:g} moved", budget_ids)

    risks = {(f"r{no}-" + r["intervention_id"], r["hazard"]): r["reason"].strip()
             for r in plan["accepted_risks"]}
    accepted = []
    for f in houses:
        for h in counting:
            share = properties(f)["zone_shares"][h]
            if share < .5:
                continue
            reason = risks.get((f["id"], h))
            if not reason:
                check("safe_housing", False, f"{f['id']} has {h} zone share {share:g} without an accepted reason",
                      measurements[f["id"]]["receipts"])
            accepted.append(f"{f['id']} in {h} (zone share {share:g}): {reason}")
    check("safe_housing", True, "Accepted housing exposure: " + " | ".join(accepted) if accepted else
          "No housing exceeds the counting-hazard threshold", site_receipts(houses))

    checked = hazards if req["goal"] == "quality" else counting
    keys = [f"hazard.{h}.residents_in_zone" for h in hazards]
    comparison_ids = sources(keys) | site_receipts(housing)
    for h in hazards:
        before, after = exposed(previous, h), exposed(snap, h)
        if after < -1e-6 or h in checked and after > before + 1e-6:
            check("no_worse", False, f"{h} exposure changed from {before:g} to {after:g}", comparison_ids)
    check("no_worse", True, "Exposure stayed level or fell for every required hazard versus the previous round",
          comparison_ids)

    key = topic(req)
    design_only = bool(features) and not measured
    is_safety = req["goal"] == "safety"
    scored_goal = key in hazards and key != "hot_days" if is_safety else key in ("green", "solar", "wind")
    goal_ids = receipts | comparison_ids
    if design_only:
        reply = plan["reply"]
        disclosure = " ".join(reply.get(k, "") for k in ("explanation", "limits")).lower()
        # The planner supplies the disclosure, which is also visible in replay.
        quantity = r"(?:count|number|exposure|metric|ledger|measur|resident)"
        unchanged = r"(?:unchanged|stay(?:s)? the same|remain(?:s)? the same|do(?:es)? not (?:change|fall|move|reduce)|won.t (?:change|move)|no (?:measured |modelled |modeled )?(?:effect|change|reduction))"
        honest = (re.search(quantity + r"[^.!?]{0,90}" + unchanged, disclosure)
                  or re.search(unchanged + r"[^.!?]{0,90}" + quantity, disclosure)
                  or re.search(r"no (?:measured |modelled |modeled )?" + quantity + r"\w* (?:will )?(?:moves?|changes?|falls?|improves?)", disclosure))
        improved = (not scored_goal or req["issue"] is None) and reply["approach"] == "unscored_only" and honest
        detail = ("The reply explains the unmodelled design's unchanged counts" if improved else
                  "A selected scored issue requires an improvement" if scored_goal and req["issue"] else
                  "The reply must explicitly disclose that measured counts stay unchanged")
    elif is_safety and scored_goal:
        improvement = exposed(previous, key) - exposed(snap, key)
        improved = improvement > 0
        detail = f"{key} exposure reduction versus the previous round: {improvement:g} residents"
    elif not is_safety and key in ("green", "heat_comfort"):
        added = snap["delta.green_area"]["value"]
        improved = added > 0
        detail = f"Additional measured green area: {added:g} m²"
    elif not is_safety and key in ("solar", "wind"):
        layer = "solar_pvout" if key == "solar" else "wind_speed_100m"
        city_mean = NUMBERS[f"info.{layer}_mean"]
        goal_ids.add(city_mean["call_id"])
        values = [measurements[f["id"]][layer]["value"] for f in measured
                  if effect(properties(f)) == "energy_site" and energy_key(properties(f)) == layer]
        improved = bool(values) and max(values) > city_mean["value"]
        detail = f"Highest new {layer} mean {max(values, default=0):g}, city mean {city_mean['value']:g}"
    else:
        improved = False
        detail = "This issue has no scored metric for the proposed changes"
    check("goal_met", bool(improved), detail, goal_ids)
    residents = previous["city.residents_2025"]["value"] + placed - moved
    check("challenge", residents >= 100000, f"The city retains {residents:g} residents", budget_ids)
    return snap, locks


def rebuild(folder,state,features,ledger,issues,numbers):
    build_variant(folder,features)
    write(folder/"state.json",state)
    write(folder/"ledger.json",ledger)
    write(folder/"issues.json",issues)
    from scripts.set_number import write_variant_numbers
    write_variant_numbers(folder/"numbers.json",numbers)
    original=baseline()
    diff={}
    for k,v in ledger.items():
        if k.startswith("delta."):continue
        base=original.get(k,{}).get("value")
        if base is None and k.endswith((".solar_pvout",".wind_speed_100m")):
            base=NUMBERS["info."+k.rsplit(".",1)[1]+"_mean"]["value"]
        if base is None and (k=="green_area" or k.endswith(".area")):base=0
        diff[k]={"original":base,"utopia":v["value"],"ledger_key":k}
    write(folder/"diff.json",diff)
    write(folder/"overlays.json",{"source":"../../baseline/overlays/index.json"})

async def run_round(store,client,req,stage,*,planner_mode="live",analyst=False,context_override=None,
                    planner_fixture=None,site_screen=None):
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
            candidates=suggest(used_features=existing,issue=topic(req));city=design_area();issues=issue_catalog()
        headlines=[]
        for r in state["rounds"][:state["head"]]:
            rd=store.draft/"rounds"/str(r["round"])/"reasoning.json"
            if rd.exists():headlines.append(load(rd)["reply"]["headline"])
        audit={}
        async def verify(features,plan):
            audit.clear()
            from .feedback import stamp_measurements
            stage("grading")
            measures=await measure(client,features,no,audit)
            stage("ledger")
            snapshot,locks=grade(features,measures,plan,req,previous,no,existing=existing)
            stamp_measurements(features,measures)
            stage("locks")
            return measures,snapshot,locks
        fixture_options={}
        if planner_fixture is not None:fixture_options["fixtures"]=planner_fixture
        if site_screen is not None:fixture_options["screen"]=site_screen
        outcome=await plan_city_round(client,req,state,existing,previous,NUMBERS,
            (cache,blocks,candidates,city,issues),headlines=headlines,analyst=analyst,store=store,stage=stage,
            planner_mode=planner_mode,grade=verify,**fixture_options)
        reasoning=outcome["reasoning"]
        if outcome["status"]=="failed":
            from uuid import uuid4
            write(store.work/"failed"/uuid4().hex/"rounds"/str(no)/"reasoning.json",reasoning)
            raise ValueError("Round rejected. "+" | ".join(a["violations"][0] for a in reasoning["attempts"]))
        features=outcome["features"];measures,snapshot,locks=outcome["grading"]
        feedback=outcome["feedback"]
        stage("save_state")
        prior=state["rounds"][no-2]["state_ref"] if no>1 else None
        count=state["rounds"][no-2]["feature_count"] if no>1 else 0
        ref,receipts,echo_ids=await publish_state(client,features,prior,count)
        active=state["rounds"][:no-1]
        record=dict(round=no,request=req,state_ref=ref,parent_ref=prior,echo_call_ids=echo_ids,**audit,save_call_ids=receipts,feature_count=len(existing)+len(features),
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
            reasoning["receipts"]=dict(audit,state_ref=ref,save_call_ids=receipts,echo_call_ids=echo_ids)
            for entry in reasoning["interventions"]:
                sid=entry["intervention_id"]
                m=measures.get(sid,{})
                paths=site_factor_paths(m)
                entry["effects"]={"measurements":m,"residents_placed":entry.get("residents"),
                                  "ledger_keys":[k for k,v in snapshot.items() if k.startswith("delta.") and any(
                                      f.get("source_path","").startswith(sid+".") or
                                      (f.get("call_id"),f.get("source_path")) in paths
                                      for t in v["terms"] for f in t["factors"])]}
            write(rd/"reasoning.json",reasoning)
            prior_numbers=load(store.draft/"numbers.json") if (store.draft/"numbers.json").exists() else {}
            numeric=dict(prior_numbers)
            for site,m in measures.items():
                for k in ("area","population","built_surface","greenness","solar_pvout","wind_speed_100m"):
                    if k in m:
                        f=m[k]
                        numeric[f"site.{site}.{k}"]=dict(value=f["value"],call_id=f["call_id"],source="read_sites: "+f["source_path"],unit={"area":"m²","greenness":"NDVI","population":"people","built_surface":"m²","solar_pvout":"kWh/kWp/day","wind_speed_100m":"m/s"}[k])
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
