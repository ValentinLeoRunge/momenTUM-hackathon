"""Prepare the data the digital twin loads (twin/data/*).

- buildings.geojson : every Overture building whose centre lies in the city (mainland boundary),
                      tagged with the hazard zones it sits in (sampled from the PangeAI grid at its
                      centre) and whether it is in a retreat cell (removed in the utopia).
- new_buildings.geojson : procedural mid-rise blocks inside the two new districts (design, not data).
- overlays/*.png : hazard zones (in_zone share) as transparent PNGs on the grid's bounds.
- plan.geojson / systems.geojson / boundary.geojson / stats.json : projects and their numbers.
"""
import glob, json, math, os, zlib
import numpy as np
import rasterio
from rasterio.features import geometry_mask
from PIL import Image
from shapely.geometry import shape, mapping, box
from shapely.prepared import prep

OUT = "twin/data"
os.makedirs(f"{OUT}/overlays", exist_ok=True)
H = rasterio.open("data/raw/hazards_people_100m.tif")
B = {n: np.nan_to_num(H.read(i + 1).astype("float64")) for i, n in enumerate(H.descriptions)}
T = H.transform
geom = shape(json.load(open("data/boundary_mainland.geojson"))["features"][0]["geometry"])
pgeom = prep(geom)
retreat = np.load("data/retreat_mask.npy")

ZONES = {"landslide": B["landslide:in_zone"] > 0, "wildfire": B["wildfire:in_zone"] > 0,
         "flood_coast": B["flood_coast"] > 0, "flood_river": B["flood_river:in_zone"] > 0,
         "liquefaction": B["liquefaction:in_zone"] > 0}

CODE = {"landslide": "l", "wildfire": "w", "flood_coast": "c", "flood_river": "r", "liquefaction": "q"}

def rnd(c, nd=5):
    if isinstance(c, (list, tuple)):
        return [rnd(x, nd) for x in c]
    return round(c, nd)

# ---- buildings ----------------------------------------------------------------
feats, seen = [], set()
for fn in sorted(glob.glob("data/raw/buildings/*.geojson")):
    for f in json.load(open(fn))["features"]:
        fid = f["properties"].get("id")
        if fid in seen:
            continue
        seen.add(fid)
        g = shape(f["geometry"])
        c = g.representative_point()
        if not pgeom.contains(c):
            continue
        r, cc = rasterio.transform.rowcol(T, c.x, c.y)
        if not (0 <= r < H.shape[0] and 0 <= cc < H.shape[1]):
            continue
        p = f["properties"]
        h = p.get("height")
        if not h:
            fl = p.get("num_floors")
            h = fl * 3.0 if fl else 4.0 + (zlib.crc32(str(fid).encode()) % 5)  # unknown height: 4-8 m (Overture heights are sparse here)
        z = "".join(CODE[k] for k, m in ZONES.items() if m[r, cc])  # e.g. "lw" = landslide + wildfire
        feats.append({"type": "Feature", "geometry": {"type": g.geom_type, "coordinates": rnd(mapping(g.simplify(0.00001))["coordinates"])},
                      "properties": {"h": round(float(h), 1), "z": z, "r": int(bool(retreat[r, cc]))}})
print("buildings in city:", len(feats), "in retreat cells:", sum(f["properties"]["r"] for f in feats))
json.dump({"type": "FeatureCollection", "features": feats}, open(f"{OUT}/buildings.geojson", "w"), separators=(",", ":"))

# ---- procedural blocks in new districts ---------------------------------------
plan = json.load(open("data/plan.geojson"))
blocks = []
for f in plan["features"]:
    if f["properties"]["kind"] != "new_district":
        continue
    poly = shape(f["geometry"])
    minx, miny, maxx, maxy = poly.bounds
    dx, dy = 0.00055, 0.00040   # ~50 m x 45 m pitch
    bw, bh = 0.00034, 0.00016   # ~32 m x 18 m footprint
    i = 0
    y = miny
    while y < maxy:
        x = minx
        while x < maxx:
            b = box(x, y, x + bw, y + bh)
            if poly.contains(b):
                i += 1
                floors = 5 + (i % 3)  # 5-7 floors
                blocks.append({"type": "Feature", "geometry": rnd(mapping(b)) if False else {"type": "Polygon", "coordinates": rnd(mapping(b)["coordinates"])},
                               "properties": {"h": floors * 3.2, "district": f["properties"]["name"]}})
            x += dx
        y += dy
print("procedural blocks:", len(blocks))
json.dump({"type": "FeatureCollection", "features": blocks}, open(f"{OUT}/new_buildings.geojson", "w"), separators=(",", ":"))

# ---- overlays -------------------------------------------------------------------
inside = ~geometry_mask([geom], H.shape, T)
COLORS = {"landslide": (191, 112, 42), "wildfire": (230, 57, 30), "flood_coast": (30, 120, 230),
          "flood_river": (60, 170, 240), "liquefaction": (160, 90, 200), "quake_pga": (200, 40, 120)}
for hz, col in COLORS.items():
    band = B[f"{hz}:in_zone"] if f"{hz}:in_zone" in B else B[hz]
    a = (np.clip(band, 0, 1) * 170 * inside).astype("uint8")
    rgba = np.zeros(band.shape + (4,), "uint8")
    rgba[..., :3] = col
    rgba[..., 3] = a
    Image.fromarray(rgba, "RGBA").save(f"{OUT}/overlays/{hz}.png")
# retreat park belt overlay
rgba = np.zeros(retreat.shape + (4,), "uint8"); rgba[..., :3] = (60, 180, 90); rgba[..., 3] = (retreat * 150).astype("uint8")
Image.fromarray(rgba, "RGBA").save(f"{OUT}/overlays/retreat.png")
# population heat (today / after), people per cell, log scale
after = np.load("data/pop_after.npy")
for name, arr in [("pop_today", B["population"] * inside), ("pop_after", after * inside)]:
    v = np.log1p(arr) / np.log1p(300)
    rgba = np.zeros(arr.shape + (4,), "uint8"); rgba[..., 0] = 255; rgba[..., 1] = (200 * (1 - np.clip(v, 0, 1))).astype("uint8"); rgba[..., 2] = 60
    rgba[..., 3] = (np.clip(v, 0, 1) * 180).astype("uint8")
    Image.fromarray(rgba, "RGBA").save(f"{OUT}/overlays/{name}.png")
w, s, e, n = H.bounds.left, H.bounds.bottom, H.bounds.right, H.bounds.top

# ---- projects and stats ---------------------------------------------------------
json.dump(json.load(open("data/plan.geojson")), open(f"{OUT}/plan.geojson", "w"), separators=(",", ":"))
json.dump(json.load(open("data/systems.geojson")), open(f"{OUT}/systems.geojson", "w"), separators=(",", ":"))
json.dump(json.load(open("data/boundary_mainland.geojson")), open(f"{OUT}/boundary.geojson", "w"), separators=(",", ":"))
stats = {"overlay_bounds": [[w, n], [e, n], [e, s], [w, s]],
         "plan": json.load(open("data/plan_summary.json")), "systems": json.load(open("data/systems_summary.json")),
         "receipts": {"boundary": "3f0ba727d07dd132", "baseline_check_city": "636d7db8eb25ea4e",
                      "grid_hazards": "d569d8d7e45832d4", "grid_energy": "104b936a25f56717",
                      "homes_ref": "61d89eba776420bb", "homes_save": "e499c4c7cf3ebf17",
                      "homes_verified": ["49e9af9acc61f3d8", "c5ac1b5a518c0f81"],
                      "systems_ref": "6639b01d4c52b282", "systems_save": "09221d1af5830f21",
                      "systems_verified": ["51b3857766c69e35", "580ae8239bc959b2", "2b7c6f4c95c5adc0", "c1aa3468555ac9ab"]}}
json.dump(stats, open(f"{OUT}/stats.json", "w"), indent=1)
for fn in sorted(glob.glob(f"{OUT}/*")):
    if os.path.isfile(fn):
        print(fn, round(os.path.getsize(fn) / 1e6, 2), "MB")
