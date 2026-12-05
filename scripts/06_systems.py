"""City systems placed by the numbers: solar, wind, shelters, transit, green belt.

Every site comes from the PangeAI grids (call ids in data/call_log.jsonl); every assumption that is
NOT from the toolkit is listed in ASSUMPTIONS and in the README, so judges can see what is ours.
"""
import json
import numpy as np
import rasterio
from rasterio.features import geometry_mask, shapes
from scipy import ndimage
from shapely.geometry import shape, mapping, Point, LineString
from shapely.ops import unary_union

ASSUMPTIONS = {
    "electricity_per_person_mwh_yr": 4.0,   # planning value, order of Chile's per-capita use; verify (Ember/OWID) before hand-in
    "cooling_headroom": 0.15,               # reserve on top; cooling demand is low here (CDD 2041-60 ~300, see grid)
    "solar_ground_mwp_per_ha": 0.5,         # utility PV incl. spacing
    "rooftop_kwp_per_m2_footprint": 0.06,   # 30 % of roof usable at 0.2 kWp/m2
    "wind_turbine_mw": 4.2,
    "wind_capacity_factor": 0.30,           # for ~7.5 m/s mean at hub height; verify with turbine power curve
    "wind_spacing_m": 500,
    "shelter_count": 24,
    "shelter_min_elevation_m": 30,         # tsunami is NOT in the toolkit; 30 m is the evacuation height used in Chile (verify, SHOA)
}

H = rasterio.open("data/raw/hazards_people_100m.tif")
E = rasterio.open("data/raw/energy_land_100m.tif")
B = {n: np.nan_to_num(H.read(i + 1).astype("float64")) for i, n in enumerate(H.descriptions)}
L = {n: np.nan_to_num(E.read(i + 1).astype("float64")) for i, n in enumerate(E.descriptions)}
T = H.transform
geom = shape(json.load(open("data/boundary_mainland.geojson"))["features"][0]["geometry"])
inside = ~geometry_mask([geom], H.shape, T)
deep_inside = ~geometry_mask([geom.buffer(-0.0008)], H.shape, T)
safe = np.load("data/safe_mask.npy")
new_mask = np.load("data/new_mask.npy")
retreat = np.load("data/retreat_mask.npy")
after = np.load("data/pop_after.npy")
pop = B["population"] * inside
CELL_HA = summary_cell_ha = json.load(open("data/plan_summary.json"))["cell_ha"]
plan = json.load(open("data/plan.geojson"))
summary = json.load(open("data/plan_summary.json"))

def xy(r, c):
    return rasterio.transform.xy(T, r, c)

def cell_poly(mask, simplify=0.0003):
    g = unary_union([shape(s) for s, v in shapes(mask.astype("uint8"), mask=mask, transform=T) if v == 1])
    return g.simplify(simplify)

feats = []
energy = {}

# ---- demand -------------------------------------------------------------------
residents = summary["residents_total"]
demand_gwh = residents * ASSUMPTIONS["electricity_per_person_mwh_yr"] / 1000 * (1 + ASSUMPTIONS["cooling_headroom"])
cdd = L["cooling_degree_days"][inside]
energy["demand_gwh_yr"] = round(demand_gwh)
energy["cooling_degree_days_mean"] = round(float(cdd.mean()))
energy["cooling_degree_days_max"] = round(float(cdd.max()))

# ---- wind: safe, buildable, windy, away from homes --------------------------------
ws = L["wind_speed_100m"]
wind_ok = safe & deep_inside & ~new_mask & (ws >= 7.0) & (B["slope"] < 20)
wind_ok &= ~ndimage.binary_dilation(new_mask, iterations=5)  # >= 500 m from new homes
cand = np.argwhere(wind_ok)
cand = cand[np.argsort(-ws[wind_ok])]
turbines = []
for r, c in cand:
    p = Point(*xy(r, c))
    if all(p.distance(q) * 111000 * 0.84 >= ASSUMPTIONS["wind_spacing_m"] for q, _ in turbines):
        turbines.append((p, (r, c)))
for i, (p, (r, c)) in enumerate(turbines):
    feats.append({"type": "Feature", "geometry": mapping(p), "properties": {
        "kind": "wind_turbine", "name": f"Viento {i + 1}", "wind_speed_100m": round(float(ws[r, c]), 2),
        "wind_power_100m": round(float(L["wind_power_100m"][r, c])), "mw": ASSUMPTIONS["wind_turbine_mw"]}})
wind_mw = len(turbines) * ASSUMPTIONS["wind_turbine_mw"]
energy["wind_turbines"] = len(turbines)
energy["wind_mw"] = wind_mw
energy["wind_gwh_yr"] = round(wind_mw * 8760 * ASSUMPTIONS["wind_capacity_factor"] / 1000)

# ---- ground solar: safe, flat, no trees, not homes/wind, best yield ---------------
pv = L["solar_pvout"]
solar_ok = safe & deep_inside & ~new_mask & (B["slope"] < 10) & (L["land_cover:tree cover"] < 0.2) \
           & (B["wildfire:non-WUI dense built-up"] < 0.2) & (pop < 5)
for p, (r, c) in turbines:
    solar_ok[max(r - 1, 0):r + 2, max(c - 1, 0):c + 2] = False
lab, n = ndimage.label(solar_ok)
sizes = ndimage.sum(solar_ok, lab, range(1, n + 1))
solar_cells = np.isin(lab, [k + 1 for k, s in enumerate(sizes) if s >= 10])
lab2, n2 = ndimage.label(solar_cells)
solar_mwp = 0.0
solar_gwh = 0.0
for k in range(1, n2 + 1):
    m = lab2 == k
    mwp = m.sum() * CELL_HA * ASSUMPTIONS["solar_ground_mwp_per_ha"]
    gwh = mwp * float(pv[m].mean()) * 365 / 1000
    solar_mwp += mwp; solar_gwh += gwh
    feats.append({"type": "Feature", "geometry": mapping(cell_poly(m)), "properties": {
        "kind": "solar_farm", "name": f"Solar {k}", "area_ha": round(m.sum() * CELL_HA, 1), "mwp": round(mwp, 1),
        "solar_pvout_kwh_per_kwp_day": round(float(pv[m].mean()), 3), "gwh_yr": round(gwh, 1)}})
energy["solar_ground_mwp"] = round(solar_mwp, 1)
energy["solar_ground_gwh_yr"] = round(solar_gwh)

# ---- rooftop solar on every roof that stays + the new districts -----------------
# footprint = GHSL built surface (m2 per cell) outside the retreat cells, plus new-district footprints
built = B["built_surface"] * inside
kept = np.where(retreat, 0, built)
new_fp = sum(f["properties"].get("built_m2", 0) for f in plan["features"] if f["properties"]["kind"] == "new_district")
roof_kwp = (kept.sum() + new_fp) * ASSUMPTIONS["rooftop_kwp_per_m2_footprint"]
roof_gwh = ((kept * pv).sum() + new_fp * float(pv[new_mask].mean())) * ASSUMPTIONS["rooftop_kwp_per_m2_footprint"] * 365 / 1e6
energy["roof_footprint_m2"] = round(kept.sum() + new_fp)
energy["rooftop_mwp"] = round(roof_kwp / 1000, 1)
energy["rooftop_gwh_yr"] = round(roof_gwh)
local = energy["wind_gwh_yr"] + energy["solar_ground_gwh_yr"] + energy["rooftop_gwh_yr"]
energy["local_renewable_gwh_yr"] = local
energy["local_share_of_demand"] = round(local / demand_gwh, 2)
energy["grid_gwh_yr"] = max(0, round(demand_gwh - local))

# ---- shelters: on safe ground, close to the people who still live in a zone ------
zone_any = (B["landslide:in_zone"] > 0) | (B["wildfire:in_zone"] > 0)
w = after * zone_any * inside
rows, cols = np.nonzero(w > 0)
weights = w[rows, cols]
pts = np.c_[cols, rows].astype(float)
rng = np.random.default_rng(42)
k = ASSUMPTIONS["shelter_count"]
cent = pts[rng.choice(len(pts), k, replace=False, p=weights / weights.sum())]
for _ in range(50):  # weighted k-means on the grid
    d = ((pts[:, None, :] - cent[None, :, :]) ** 2).sum(-1)
    a = d.argmin(1)
    cent = np.array([np.average(pts[a == j], axis=0, weights=weights[a == j]) if (a == j).any() else cent[j] for j in range(k)])
shelter_safe = safe & deep_inside & (B["elevation"] >= ASSUMPTIONS["shelter_min_elevation_m"])
sr, sc = np.nonzero(shelter_safe)
shelters = []
for j, (cx, cy) in enumerate(cent):
    i = ((sc - cx) ** 2 + (sr - cy) ** 2).argmin()
    r, c = sr[i], sc[i]
    served = weights[a == j].sum()
    dist = np.sqrt(((pts[a == j] - [c, r]) ** 2).sum(1)) * 100
    shelters.append((r, c, served, float(np.average(dist, weights=weights[a == j]))))
# merge clusters that snapped to the same safe cell
merged = {}
for r, c, served, d in shelters:
    if (r, c) in merged:
        s0, d0 = merged[(r, c)]
        merged[(r, c)] = (s0 + served, (d0 * s0 + d * served) / (s0 + served))
    else:
        merged[(r, c)] = (served, d)
shelters = [(r, c, s, d) for (r, c), (s, d) in merged.items()]
for j, (r, c, served, d) in enumerate(sorted(shelters, key=lambda s: -s[2])):
    feats.append({"type": "Feature", "geometry": mapping(Point(*xy(r, c))), "properties": {
        "kind": "shelter", "name": f"Refugio {j + 1}", "serves_residents": round(served),
        "mean_distance_m": round(d), "elevation_m": round(float(B["elevation"][r, c]))}})

# ---- green belt: retreat cells become park, land-cover accounting --------------
green_classes = ["land_cover:tree cover", "land_cover:shrubland", "land_cover:grassland", "land_cover:cropland", "land_cover:wetland"]
green_share = sum(L[c] for c in green_classes)
built_share = L["land_cover:built-up"]
green_before_ha = float((green_share * inside).sum()) * CELL_HA
lost_ha = (float((green_share * new_mask).sum()) + float((green_share * solar_cells).sum()) * 0.3) * CELL_HA  # PV keeps ~70 % ground cover
gained_ha = float((built_share * retreat).sum()) * CELL_HA  # built-up in retreat cells is unsealed and replanted
biomass_lost_t = float((L["biomass"] * new_mask).sum())
green = {"green_ha_today": round(green_before_ha), "green_ha_lost": round(lost_ha), "green_ha_gained": round(gained_ha),
         "green_ha_after": round(green_before_ha - lost_ha + gained_ha), "biomass_carbon_lost_t": round(biomass_lost_t),
         "biomass_carbon_today_t": round(float((L['biomass'] * inside).sum()))}

# ---- transit: BRT spine routed on the real road network (Overture roads export) ----
import networkx as nx
homes = [f for f in plan["features"] if f["properties"]["kind"] in ("new_district", "core_infill")]
stops = [(shape(f["geometry"]).representative_point(), f["properties"]["name"]) for f in homes
         if f["properties"]["kind"] == "new_district" or f["properties"].get("residents", 0) > 5000]
stops.sort(key=lambda s: -s[0].x)  # east to west, ending in Playa Ancha
G = nx.Graph()
MAIN = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential"}
for f in json.load(open("data/raw/roads.geojson"))["features"]:
    if f["properties"].get("class") not in MAIN:
        continue
    g = f["geometry"]
    for coords in ([g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]):
        pts = [(round(x, 6), round(y, 6)) for x, y in coords]
        for a, b in zip(pts, pts[1:]):
            d = np.hypot((a[0] - b[0]) * 93300, (a[1] - b[1]) * 110900)
            # BRT prefers main roads: residential streets cost double
            w = d * (1.0 if f["properties"]["class"] != "residential" else 2.0)
            G.add_edge(a, b, weight=w, length=d)
G = G.subgraph(max(nx.connected_components(G), key=len)).copy()
nodes = np.array(list(G.nodes))
def snap(p):
    return tuple(nodes[((nodes - [p.x, p.y]) ** 2).sum(1).argmin()])
route = []
for (a, _), (b, _) in zip(stops, stops[1:]):
    path = nx.shortest_path(G, snap(a), snap(b), weight="weight")
    route += path if not route else path[1:]
line = LineString(route)
length_km = sum(G[u][v]["length"] for u, v in zip(route, route[1:])) / 1000
# exposure of the line: share of its length on landslide / wildfire cells
rr, cc = rasterio.transform.rowcol(T, [p[0] for p in route], [p[1] for p in route])
rr = np.clip(rr, 0, H.shape[0] - 1); cc = np.clip(cc, 0, H.shape[1] - 1)
feats.append({"type": "Feature", "geometry": mapping(line.simplify(0.0001)), "properties": {
    "kind": "transit", "name": "Línea Meseta–Puerto (BRT)", "length_km": round(length_km, 1),
    "stops": [s[1] for s in stops], "routed_on": "Overture roads (export_features 87caf61222accd53)",
    "share_of_vertices_in_landslide_zone": round(float((B["landslide:in_zone"][rr, cc] > 0).mean()), 2)}})
rail = unary_union([shape(f["geometry"]) for f in json.load(open("data/raw/railways.geojson"))["features"]])
for p, name in stops:
    feats.append({"type": "Feature", "geometry": mapping(p), "properties": {
        "kind": "transit_stop", "name": f"Parada {name}", "distance_to_rail_km": round(p.distance(rail) * 101, 2)}})

json.dump({"type": "FeatureCollection", "features": feats}, open("data/systems.geojson", "w"))
out = {"assumptions": ASSUMPTIONS, "energy": energy, "green": green,
       "shelters": {"count": len(shelters), "residents_still_in_a_zone": round(weights.sum()),
                    "mean_distance_m": round(float(np.average([s[3] for s in shelters], weights=[s[2] for s in shelters])))}}
json.dump(out, open("data/systems_summary.json", "w"), indent=2)
print(json.dumps(out, indent=2))
print("features:", {k: sum(f["properties"]["kind"] == k for f in feats) for k in set(f["properties"]["kind"] for f in feats)})
