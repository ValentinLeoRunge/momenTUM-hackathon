"""Plan the utopia on the 100 m grid.

Inputs (all PangeAI exports, see data/call_log.jsonl):
  data/raw/hazards_people_100m.tif  (export_grid d569d8d7e45832d4)
  data/raw/energy_land_100m.tif     (export_grid 104b936a25f56717)
  data/safe_mask.npy, data/protected_mask.npy (scripts/03_safe_ground.py)

Rules (our design choices, stated so judges can re-run them):
  * New homes only on safe ground: outside landslide, wildfire, coastal and river flood zones,
    slope < 15 deg, not protected, tree cover < 30 % (keep carbon), not water.
  * New districts: 180 residents per hectare (mid-rise, 5-6 floors).
  * Core infill: safe cells that are already dense built-up may grow to 300 residents per ha.
  * Retreat: whole 100 m cells are emptied, riskiest first
    (score = landslide in_zone + wildfire in_zone + slope/30), plus every flood cell,
    until the new capacity is used. Emptied cells become the "Quebradas Verdes" park belt.
  * Nobody leaves the boundary: residents moved == residents placed.
"""
import json
import numpy as np
import rasterio
from rasterio.features import geometry_mask, shapes
from scipy import ndimage
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

NEW_DENSITY_HA = 180   # residents per ha in new districts (mid-rise, 5-6 floors)
CORE_MAX_HA = 300      # residents per ha cap for infill in the existing safe core
MIN_DISTRICT_CELLS = 25  # drop safe patches smaller than this (cells) for new districts

H = rasterio.open("data/raw/hazards_people_100m.tif")
E = rasterio.open("data/raw/energy_land_100m.tif")
B = {n: np.nan_to_num(H.read(i + 1).astype("float64")) for i, n in enumerate(H.descriptions)}
L = {n: np.nan_to_num(E.read(i + 1).astype("float64")) for i, n in enumerate(E.descriptions)}
geom = shape(json.load(open("data/boundary_mainland.geojson"))["features"][0]["geometry"])
inside = ~geometry_mask([geom], H.shape, H.transform)
safe = np.load("data/safe_mask.npy")
# homes only on cells that lie fully inside the boundary (cell centre >= ~80 m from the edge),
# so no placed resident ends up outside the judged boundary
deep_inside = ~geometry_mask([geom.buffer(-0.0008)], H.shape, H.transform)

pop = B["population"] * inside
# grid cells are in degrees: ~84 m x 99 m here, so one cell is not one hectare
lat0 = rasterio.transform.xy(H.transform, H.shape[0] / 2, 0)[1]
CELL_HA = abs(H.transform.a * 111320 * np.cos(np.radians(lat0)) * H.transform.e * 110574) / 1e4
NEW_DENSITY = NEW_DENSITY_HA * CELL_HA   # residents per cell
CORE_MAX = CORE_MAX_HA * CELL_HA
dense_core = B["wildfire:non-WUI dense built-up"] > 0.5

# ---- capacity -------------------------------------------------------------
new_ok = safe & deep_inside & ~dense_core & (L["land_cover:tree cover"] < 0.3) & (L["land_cover:water"] < 0.1) & (pop < 20)
lab, n = ndimage.label(new_ok)
sizes = ndimage.sum(new_ok, lab, range(1, n + 1))
keep = np.isin(lab, [k + 1 for k, s in enumerate(sizes) if s >= MIN_DISTRICT_CELLS])
new_cells = keep
new_cap = np.where(new_cells, NEW_DENSITY - pop, 0).clip(0)
core_cells = safe & deep_inside & dense_core
core_cap = np.where(core_cells, CORE_MAX - pop, 0).clip(0)
capacity = new_cap.sum() + core_cap.sum()

# ---- retreat --------------------------------------------------------------
flood = (B["flood_coast"] > 0) | (B["flood_river:in_zone"] > 0)
risk = B["landslide:in_zone"] + B["wildfire:in_zone"] + B["slope"] / 30
cand = inside & (pop > 0) & ~safe & ((B["landslide:in_zone"] > 0) | (B["wildfire:in_zone"] > 0) | flood)
order = np.argsort(-(risk + 10 * flood)[cand])
cand_idx = np.flatnonzero(cand)[order]
cum = np.cumsum(pop.ravel()[cand_idx])
take = cand_idx[cum <= capacity]
retreat = np.zeros_like(cand)
retreat.ravel()[take] = True
moved = pop[retreat].sum()

# ---- place the moved residents: core infill first (short moves), then new districts
added = np.zeros_like(pop)
left = moved
c = min(left, core_cap.sum()); added += core_cap * (c / core_cap.sum()); left -= c
added += new_cap * (left / new_cap.sum())

after = pop - np.where(retreat, pop, 0) + added
assert abs(after.sum() - pop.sum()) < 1, "population must be conserved"

# ---- exposure before / after ---------------------------------------------
zones = {"landslide": "landslide:in_zone", "wildfire": "wildfire:in_zone", "flood_coast": "flood_coast",
         "flood_river": "flood_river:in_zone", "liquefaction": "liquefaction:in_zone", "quake_pga": "quake_pga:in_zone"}
result = {"residents_total": round(pop.sum()), "residents_moved": round(moved),
          "capacity_new_districts": round(new_cap.sum()), "capacity_core_infill": round(core_cap.sum()),
          "cell_ha": round(CELL_HA, 4), "new_district_area_km2": round(new_cells.sum() * CELL_HA / 100, 2),
          "retreat_area_km2": round(retreat.sum() * CELL_HA / 100, 2),
          "hazards": {}}
for hz, band in zones.items():
    z = B[band]
    result["hazards"][hz] = {"before": round((pop * z).sum()), "after": round((after * z).sum())}
built = B["built_surface"] * inside
result["built_m2_in_retreat_cells"] = round(built[retreat].sum())

# ---- polygons -------------------------------------------------------------
def polys(mask, values=None, min_cells=1):
    out = []
    lab, n = ndimage.label(mask)
    for k in range(1, n + 1):
        m = lab == k
        if m.sum() < min_cells:
            continue
        g = unary_union([shape(s) for s, v in shapes(m.astype("uint8"), mask=m, transform=H.transform) if v == 1])
        out.append((g, m))
    return out

feats = []
names = iter(["Meseta Sur", "Alto Laguna Verde", "Curauma Norte", "Placilla Oeste", "Mirador Pacífico",
              "Altos del Puerto", "Cumbre Este", "Terraza Alta", "Loma Nueva", "Vista Peñuelas"] + [f"Barrio {i}" for i in range(11, 60)])
for g, m in sorted(polys(new_cells, min_cells=MIN_DISTRICT_CELLS), key=lambda t: -t[1].sum()):
    res = added[m].sum()
    feats.append({"type": "Feature", "geometry": mapping(g.simplify(0.0003)),
                  "properties": {"kind": "new_district", "name": next(names), "residents": round(res),
                                 "built_m2": round(res * 35 / 5.5),  # 35 m2 floor per person, 5.5 floors
                                 "area_ha": round(m.sum() * CELL_HA, 1), "density_per_ha": NEW_DENSITY_HA}})
for i, (g, m) in enumerate(polys(core_cells, min_cells=3)):
    res = added[m].sum()
    if res < 50:
        continue
    feats.append({"type": "Feature", "geometry": mapping(g.simplify(0.0003)),
                  "properties": {"kind": "core_infill", "name": f"Plan infill {i + 1}", "residents_added": round(res),
                                 "residents": round(after[m].sum()), "area_ha": round(m.sum() * CELL_HA, 1)}})
for i, (g, m) in enumerate(polys(retreat, min_cells=4)):
    feats.append({"type": "Feature", "geometry": mapping(g.simplify(0.0003)),
                  "properties": {"kind": "retreat_park", "name": f"Quebrada Verde {i + 1}",
                                 "residents_relocated": round(pop[m].sum()), "area_ha": round(m.sum() * CELL_HA, 1)}})

json.dump({"type": "FeatureCollection", "features": feats}, open("data/plan.geojson", "w"))
np.save("data/pop_after.npy", after)
np.save("data/retreat_mask.npy", retreat)
np.save("data/new_mask.npy", new_cells)
json.dump(result, open("data/plan_summary.json", "w"), indent=2)
print(json.dumps(result, indent=2))
print("features:", {k: sum(f["properties"]["kind"] == k for f in feats) for k in ["new_district", "core_infill", "retreat_park"]})
