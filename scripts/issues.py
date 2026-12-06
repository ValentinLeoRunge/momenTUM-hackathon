"""Publish issue chips from the toolkit's hazard and availability catalogues."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.geoio import BASE, CACHE, DATA, ROOT, read, save

# Name each hazard by the worst case the judges re-run it under (brief: "Worst case only").
WORST_CASE={
    "flood_river":"River flood · 1-in-500-year",
    "flood_coast":"Coastal flood · 1-in-1000-year storm tide + 2100 sea level",
    "liquefaction":"Earthquake + liquefaction · 1-in-475-year shaking",
    "quake_pga":"Earthquake + liquefaction · 1-in-475-year shaking",
    "landslide":"Landslide · susceptibility map",
    "wildfire":"Wildfire · wildland-urban edge and burns 2017–2024",
    "hot_days":"Extreme heat · days above 35 °C, 2041–2060 high emissions",
}

def catalog():
    hazards=read(BASE/"hazards.json")
    layers=read(ROOT/"log/responses"/(hazards[0]["call_id"]+".json"))["payload"]["layers"]
    available={v["name"] for v in layers if v["available"]}
    result=[]
    for h in hazards:
        name=h["name"]
        if h["comparison"].startswith("via "):continue
        related=[other["name"] for other in hazards if other["comparison"]=="via "+name]
        effect="none" if "city-wide" in h["comparison"] else "weak" if h["grain_m"]>=1000 else "measurable"
        result.append(dict(id=name,goal="safety",title=WORST_CASE.get(name) or ("Earthquake and liquefaction" if related else h["title"]),
            metric="hazard."+name+".residents_in_zone",layers=related+[name],
            hint_effect_classes=["none"] if effect=="none" else ["relocate_out","house","none"],relocation_effect=effect))
    for ident,title,metric,names,hints in [
        ("green","Green space","green_area",["greenness","land_cover","tree_height"],["green"]),
        ("solar","Solar energy","solar_pvout.mean",["solar_pvout"],["energy_site"]),
        ("wind","Wind energy","wind_speed_100m.mean",["wind_speed_100m"],["energy_site"]),
        ("heat_comfort","Heat comfort",None,["cooling_degree_days","hot_days"],["green","none"]),
        ("nature_access","Access to nature",None,["distance_to:protected_areas"],["none"])]:
        if all(name.removeprefix("distance_to:") in available for name in names):
            result.append(dict(id=ident,goal="quality",title=title,metric=metric,layers=names,hint_effect_classes=hints,relocation_effect="none"))
    return result

if __name__=="__main__":
    for path in (DATA/"issues.json",CACHE/"issues.json"):save(path,catalog())
