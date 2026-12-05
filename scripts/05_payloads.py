"""Write compact save_shapes payloads from data/plan.geojson (coords rounded to 5 decimals ~1 m)."""
import json
def rnd(o):
    if isinstance(o, float): return round(o, 5)
    if isinstance(o, list): return [rnd(x) for x in o]
    if isinstance(o, dict): return {k: rnd(v) for k, v in o.items()}
    return o
fc = json.load(open("data/plan.geojson"))
homes = [f for f in fc["features"] if f["properties"]["kind"] != "retreat_park"]
parks = [f for f in fc["features"] if f["properties"]["kind"] == "retreat_park"]
for name, fs, pre in [("homes", homes, "home_"), ("parks", parks, "park_")]:
    out = [{"id": f"{pre}{i + 1}", "geometry": rnd(f["geometry"]), "properties": f["properties"]} for i, f in enumerate(fs)]
    json.dump(out, open(f"data/save_{name}.json", "w"), separators=(",", ":"), ensure_ascii=False)
    print(name, len(out))
