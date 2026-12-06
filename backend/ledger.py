"""Build and independently evaluate signed-product exposure ledgers."""
import copy
import math
from .files import BASE,RESPONSES,load,lookup

def factor(value, call_id, path, round_no=0):
    return dict(value=value,call_id=call_id,source_path=path,round=round_no,kind="pangeai" if call_id else "design_input")

def term(sign,*factors):
    return {"sign":sign,"factors":list(factors)}

def total(terms):
    return math.fsum(t["sign"]*math.prod(f["value"] for f in t["factors"]) for t in terms)

def metric(terms,unit):
    return dict(terms=terms,unit=unit,value=total(terms))

def baseline(numbers=None):
    numbers=numbers if numbers is not None else load(BASE/"numbers.json")
    result={}
    for k,v in numbers.items():
        if k.endswith(".residents_in_zone") or k=="city.residents_2025":
            result[k]=metric([term(1,factor(v["value"],v["call_id"],v["source"].split(": ",1)[1]))],v["unit"])
    return result

from .allocation import allocate

def grade_snapshot(previous,features,measurements,round_no):
    snap=copy.deepcopy({k:v for k,v in previous.items() if not k.startswith("delta.")})
    baseline_hazards=[k for k in snap if k.endswith(".residents_in_zone")]
    for f in features:
        id=f["id"];p=f["properties"]; kind=p["effect_class"]
        if kind=="none":continue
        m=measurements[id]
        if kind in ("house","relocate_out"):
            for k in baseline_hazards:
                h=k.split(".")[1]
                if kind=="house":
                    a=factor(p["residents"],None,id+".residents",round_no)
                    t=term(1,a,m["hazards"][h]["share"])
                else:t=term(-1,m["hazards"][h]["people"])
                snap[k]["terms"].append(t)
        elif kind=="green":
            k="green_area";snap.setdefault(k,metric([],"m²"))["terms"].append(term(1,m["area"]))
        elif kind=="energy_site":
            k="wind_speed_100m" if "wind" in p["addresses"] or "wind" in p["type"].lower() else "solar_pvout"
            snap["energy."+id+"."+k]=metric([term(1,m[k])],"m/s" if k=="wind_speed_100m" else "kWh/kWp/day")
            snap["energy."+id+".area"]=metric([term(1,m["area"])],"m²")
    for k,v in list(snap.items()):
        v["value"]=total(v["terms"])
        prev=previous.get(k,{"terms":[]})
        # Append-only cumulative terms make exact deltas small enough to inspect.
        if v["terms"][:len(prev["terms"])]==prev["terms"]:
            delta=v["terms"][len(prev["terms"]):]
        else:
            delta=v["terms"]+[dict(t,sign=-t["sign"]) for t in prev["terms"]]
        snap["delta."+k]=metric(delta,v["unit"])
    return snap

def verify_ledger(ledger,features,responses=RESPONSES,logged=None):
    design={f["id"]:f["properties"] for f in features}
    seen={}
    for key,m in ledger.items():
        try:
            for t in m["terms"]:
                if t["sign"] not in (-1,1) or not t["factors"]:raise ValueError("invalid term")
                for f in t["factors"]:
                    if f["kind"]=="pangeai":
                        rid=f["call_id"]
                        if not rid or any(x in rid for x in ('/','\\','..')) or (logged is not None and rid not in logged):raise ValueError("unlogged receipt")
                        if rid not in seen:seen[rid]=load(responses/(rid+".json"))
                        actual=lookup(seen[rid],f["source_path"])
                    elif f["kind"]=="design_input":
                        fid,prop=f["source_path"].rsplit(".",1)
                        actual=design[fid][prop]
                    else:raise ValueError("unknown source kind")
                    if type(actual) not in (int,float) or not math.isfinite(actual) or actual!=f["value"]:raise ValueError(f"source mismatch: {f['source_path']}")
            if not math.isclose(total(m["terms"]),m["value"],rel_tol=0,abs_tol=1e-7):raise ValueError("arithmetic mismatch")
        except (ValueError,KeyError,OSError,TypeError,IndexError) as exc:
            raise ValueError(f"{key}: {exc}") from exc
