"""Find connected patches of safe, buildable ground (outside landslide, wildfire, coastal and
river flood zones; slope < 15 deg) inside the mainland boundary."""
import json, numpy as np, rasterio
from rasterio.features import geometry_mask
from scipy import ndimage
from shapely.geometry import shape
from shapely.ops import unary_union

src = rasterio.open("data/raw/hazards_people_100m.tif")
B = {n: np.nan_to_num(src.read(i + 1).astype("float64")) for i, n in enumerate(src.descriptions)}
geom = shape(json.load(open("data/boundary_mainland.geojson"))["features"][0]["geometry"])
inside = ~geometry_mask([geom], src.shape, src.transform)
prot = unary_union([shape(f["geometry"]) for f in json.load(open("data/raw/protected_areas.geojson"))["features"]])
protected = ~geometry_mask([prot], src.shape, src.transform, all_touched=True)
np.save("data/protected_mask.npy", protected)
ok = inside & (B["landslide:in_zone"] < 0.01) & (B["wildfire:in_zone"] < 0.01) & (B["flood_coast"] < 0.01) \
     & (B["flood_river:in_zone"] < 0.01) & (B["slope"] < 15) & (B["elevation"] > 3) & ~protected
lab, n = ndimage.label(ok)
rows = []
for k in range(1, n + 1):
    m = lab == k
    if m.sum() < 20: continue
    r, c = np.nonzero(m)
    lon, lat = rasterio.transform.xy(src.transform, r.mean(), c.mean())
    dense = (B["wildfire:non-WUI dense built-up"] * m).sum() / m.sum()
    rows.append((m.sum() / 100, lon, lat, B["population"][m].sum(), B["elevation"][m].mean(), B["slope"][m].mean(), dense))
rows.sort(reverse=True)
np.save("data/safe_mask.npy", ok)
print("safe km2 total", ok.sum()/100)
print("km2   lon       lat      pop_now  elev  slope dense_builtup_share")
for x in rows[:20]: print("%5.2f %.4f %.4f %7.0f %5.0f %5.1f %.2f" % x)
