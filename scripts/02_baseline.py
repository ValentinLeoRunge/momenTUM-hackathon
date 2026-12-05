"""Baseline: residents in each hazard zone inside the mainland boundary, from the
PangeAI export_grid file (call d569d8d7e45832d4). Should match check_city 636d7db8eb25ea4e."""
import json, numpy as np, rasterio
from rasterio.features import geometry_mask
from shapely.geometry import shape

src = rasterio.open("data/raw/hazards_people_100m.tif")
names = [d for d in src.descriptions]
B = {n: src.read(i + 1).astype("float64") for i, n in enumerate(names)}
geom = shape(json.load(open("data/boundary_mainland.geojson"))["features"][0]["geometry"])
inside = ~geometry_mask([geom], src.shape, src.transform, all_touched=False)
pop = np.nan_to_num(B["population"]) * inside
print("bands:", names)
print("residents mainland:", round(pop.sum()))
for hz in ["landslide", "wildfire", "flood_coast", "flood_river", "liquefaction", "quake_pga"]:
    key = f"{hz}:in_zone" if f"{hz}:in_zone" in B else hz
    z = np.nan_to_num(B[key])
    print(f"{hz:12s} residents in zone: {round((pop*z).sum()):>8}")
free = (np.nan_to_num(B["landslide:in_zone"]) < 0.01) & (np.nan_to_num(B["wildfire:in_zone"]) < 0.01) & inside
print("cells outside landslide+wildfire:", free.sum(), "(km2:", free.sum()/100, ") residents there:", round(pop[free].sum()))
slope = B["slope"]
ok = free & (slope < 15) & (np.nan_to_num(B["flood_coast"]) < 0.01) & (np.nan_to_num(B["flood_river:in_zone"]) < 0.01)
print("of those, slope<15 and no flood: km2", ok.sum()/100, "residents", round(pop[ok].sum()), "built m2", round((np.nan_to_num(B['built_surface'])*ok).sum()))
