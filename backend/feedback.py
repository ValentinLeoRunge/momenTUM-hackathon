"""Build evidence cards from the active city's measured sites."""
import copy
import re
from .files import BASE, FIXTURES, ROOT, load

def issue_catalog(fixture=False):
    if fixture:
        return load(FIXTURES / "issues.json")
    for path in (BASE.parent / "utopias/_cache/issues.json", ROOT / "data/derived/issues.json"):
        if path.exists():
            return load(path)
    # A previously collected cache may predate the catalogue.
    return [dict(id=h["name"], goal="safety", title=h["title"], layers=[h["name"]],
                 metric="hazard."+h["name"]+".residents_in_zone", hint_effect_classes=["none","house","relocate_out"],
                 relocation_effect="none" if "city-wide" in h["comparison"] else "weak" if h["grain_m"]>=1000 else "measurable")
            for h in load(BASE/"hazards.json")]

TOPICS = {
    "flood_coast": r"coast|storm tide|sea.level", "flood_river": r"river|fluvial|flood",
    "liquefaction": r"quak|liquef", "wildfire": r"fire|burn|smoke",
    "landslide": r"landslid|slope fail", "heat_comfort": r"heat|cool|hot",
    "green": r"green|garden|park", "solar": r"solar|photovoltaic", "wind": r"wind",
    "nature_access": r"nature|protected area"
}

def topic(req):
    key=req["issue"] or next((k for k,p in TOPICS.items() if re.search(p,req["text"] or "",re.I)),None)
    if key=="quake_pga":return "liquefaction"
    if req["goal"]=="safety" and key=="heat_comfort":return "hot_days"
    return key

def resource(req):
    key=topic(req)
    if req["goal"]=="safety" and key:
        return key+".residents_in_zone", "people"
    return {"solar":("solar_pvout.mean","kWh/kWp/day"),"wind":("wind_speed_100m.mean","m/s"),
            "heat_comfort":("hot_days.mean","days/year"),"green":("greenness.mean","NDVI"),
            "nature_access":("distance_to:protected_areas.km","km")}.get(key,(None,None))

async def supplement(client,cache,layers):
    """Fill missing *layers*, preserving recorded nulls and the input snapshot."""
    from .cache import metric_entries, HAZARDS, QUALITY
    present=set(cache.get("layers",HAZARDS+QUALITY+["population","slope"]))
    missing=sorted(set(layers)-present)
    if not missing:return cache
    result=copy.deepcopy(cache)
    for offset in range(0,len(missing),10):
        page_args={"sites_ref":cache["blocks_ref"],"boundary_ref":load(BASE/"numbers.json")["city.boundary_ref"]["value"],
                   "layers":missing[offset:offset+10]}
        seen=set()
        for page in await client.call("read_sites",page_args):
            for i,site in enumerate(page["payload"]["sites"]):
                seen.add(site["id"])
                result["blocks"][site["id"]]["metrics"].update(metric_entries(site,page["call_id"],i))
        if seen!=set(result["blocks"]):raise ValueError("Incomplete supplemental block reading")
    result["layers"]=sorted(present|set(missing))
    return result

def build_feedback(req,state,features,cache,candidates,numbers,analyst=(),allowed=None):
    key=topic(req)
    metric,unit=resource(req)
    active=[f for f in features if f["properties"].get("round",0)<=state["head"]]
    used={bid for f in active if f["properties"]["effect_class"]=="relocate_out" for bid in f["properties"].get("block_ids",[])}
    energy_sites={f["properties"].get("block_id") for f in candidates if f["properties"]["kind"]=="energy" and f["properties"].get("resource")==("solar_pvout" if key=="solar" else "wind_speed_100m")}
    rows=[]
    for ident,b in cache["blocks"].items():
        values=b["metrics"]
        v=values.get(metric)
        if not v or ident in used:continue
        # Only blocks the twin renders can be redesigned.
        if allowed is not None and ident not in allowed:continue
        if req["goal"]=="safety" and v["value"]<=0:continue
        if key in ("green","heat_comfort","nature_access") and values.get("population.mean",{}).get("value",0)<=0:continue
        if key in ("solar","wind") and ident not in energy_sites:continue
        rows.append((ident,v))
    for f in active:
        p=f["properties"]
        v=p.get("site_metrics",{}).get(metric)
        if p["effect_class"]=="house" and req["goal"]=="safety":
            share=p.get("site_metrics",{}).get(str(key)+".zone_share")
            if share and p.get("residents",0)*share["value"]>0:
                rows.append((f["id"],dict(share,rank=p["residents"]*share["value"],unit="fraction")))
        elif v and p["effect_class"]!="relocate_out" and key not in ("wind","solar"):rows.append((f["id"],v))
    rows.sort(key=lambda pair:(pair[1]["value"] if key=="green" else -pair[1].get("rank",pair[1]["value"]),pair[0]))
    selected=[]
    target=sum(v.get("rank",v["value"]) for _,v in rows)/2
    running=0
    for ident,v in rows:
        selected.append((ident,v));running+=v.get("rank",v["value"])
        if (req["goal"]=="safety" and running>=target) or (req["goal"]=="quality" and len(selected)>=5):break
    def card(ident,kind,text,ids=(),metrics=None):
        return dict(id=ident,kind=kind,source="toolkit",issue=req["issue"],block_ids=list(ids),hexes=[],place_names=[],metrics=metrics or {},text=text)
    findings=[]
    if metric:
        metrics={ident:{k:v[k] for k in ("value","call_id","source_path")}|{"unit":v.get("unit",unit)} for ident,v in selected}
        kind="hotspot" if req["goal"]=="safety" else "siting" if key in ("wind","solar") else "quality_gap"
        findings.append(card("priority",kind,"Priority sites in the remaining measured area.",[i for i,_ in selected],metrics))
    houses=[f for f in candidates if f["properties"]["kind"]=="housing"]
    findings.append(card("safe_land","safe_land","Screened housing capacity is available." if houses else "No unused housing site passed the screen."))
    if req["goal"]=="safety" and key:
        k=f"hazard.{key}.residents_in_zone"
        if k in numbers:
            n=numbers[k]
            findings.append(card("remaining","scarcity","Compare the design capacity of suggested homes with current exposure {l:"+k+"}.",
                metrics={"official_baseline":dict(value=n["value"],unit=n["unit"],call_id=n["call_id"],source_path=n["source"].split(": ",1)[-1])}))
        if numbers.get(f"hazard.{key}.city_wide",{}).get("value"):
            findings.append(card("coarse","city_wide","This layer varies little across the city."))
    return {"based_on_round":state["head"],"findings":findings+list(analyst)}

def stamp_measurements(features, measures):
    """Retain the grading receipts for use in subsequent design rounds."""
    for f in features:
        m=measures.get(f["id"],{})
        p=f["properties"]; metrics={}
        for key in ("population","built_surface","solar_pvout","wind_speed_100m"):
            if m.get(key):metrics[key+".mean"]=m[key]
        for h,entry in m.get("hazards",{}).items():
            if entry.get("share"):metrics[h+".zone_share"]=entry["share"]
        p["site_metrics"]=metrics

async def prepare_feedback(client,req,state,existing,cache,candidates,numbers,blocks,*,issue=None,allowed=None):
    """Re-measure a partially cleared block only when its remaining geometry changes."""
    from shapely.geometry import shape, mapping
    from shapely import union_all
    from .cache import metric_entries
    active=[f for f in existing if f["properties"].get("round",0)<=state["head"]]
    metric,_=resource(req)
    layers=list((issue or {}).get("layers") or ([metric.split(".")[0]] if metric else []))
    cache=await supplement(client,cache,layers)
    if not active:return cache,build_feedback(req,state,[],cache,candidates,numbers,allowed=allowed)
    cuts=union_all([shape(f["geometry"]) for f in active if f["properties"]["effect_class"]=="relocate_out"])
    cache=copy.deepcopy(cache)
    outstanding=[]
    for f in blocks:
        ident=f["id"];geom=shape(f["geometry"])
        if ident not in cache["blocks"] or cuts.is_empty or not geom.intersects(cuts):continue
        remaining=geom.difference(cuts)
        if remaining.area<=geom.area*1e-9:
            del cache["blocks"][ident]
            continue
        if remaining.area>=geom.area*(1-1e-9):continue
        outstanding.append({"type":"Feature","id":ident,"geometry":mapping(remaining),"properties":{}})
    layers=list(dict.fromkeys(layers+["population","built_surface","greenness","slope"]))
    for site in outstanding:
        # The C2 client caches this exact geometry and only reads it on first use.
        args=dict(sites=[site],layers=layers,boundary_ref=numbers["city.boundary_ref"]["value"])
        doc=(await client.call("read_sites",args))[0]
        result=doc["payload"]["sites"][0]
        if result["id"]!=site["id"]:raise ValueError("Unexpected residual block ID")
        cache["blocks"][site["id"]]["metrics"]=metric_entries(result,doc["call_id"],0)
        cache["blocks"][site["id"]]["remaining_geometry"]=site["geometry"]
    return cache,build_feedback(req,state,active,cache,candidates,numbers,allowed=allowed)
