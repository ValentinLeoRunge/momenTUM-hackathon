"""Write twin/public/data/baseline/crop.geojson: the pentagon tile the map is cut to.

A regular pentagon, point up, as small as possible while it holds the mainland
extent plus a margin, so every building, hazard zone and design stays on it.
Its tips reach past the detailed satellite scene; the wide context image fills them.
Run: python scripts/crop_mask.py
"""
import json
import math
from pathlib import Path

from pyproj import Transformer
from shapely.affinity import translate
from shapely.geometry import Polygon, mapping, shape
from shapely.ops import transform

ROOT = Path(__file__).resolve().parents[1] / 'twin/public/data/baseline'
MARGIN_M = 600

raw = json.loads((ROOT / 'extent.geojson').read_text())
extent = shape((raw.get('features') or [raw])[0]['geometry'])
to_m = Transformer.from_crs(4326, 32719, always_xy=True).transform
to_deg = Transformer.from_crs(32719, 4326, always_xy=True).transform
keep = transform(to_m, extent).buffer(MARGIN_M)


def pentagon(cx, cy, r):
    return Polygon([(cx + r * math.cos(math.radians(90 + 72 * k)), cy + r * math.sin(math.radians(90 + 72 * k))) for k in range(5)])


def smallest(cx, cy):
    lo, hi = 1_000.0, 200_000.0
    while hi - lo > 10:
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if pentagon(cx, cy, mid).contains(keep) else (mid, hi)
    return hi


# Coarse-to-fine search for the centre that needs the smallest pentagon.
c = keep.centroid
best = (smallest(c.x, c.y), c.x, c.y)
for step in (4_000, 1_000, 250, 60):
    improved = True
    while improved:
        improved = False
        for dx, dy in ((step, 0), (-step, 0), (0, step), (0, -step)):
            r = smallest(best[1] + dx, best[2] + dy)
            if r < best[0]:
                best, improved = (r, best[1] + dx, best[2] + dy), True
r, cx, cy = best
tile = transform(to_deg, pentagon(cx, cy, r))
assert transform(to_m, tile).contains(keep)
ROOT.joinpath('crop.geojson').write_text(json.dumps({'type': 'FeatureCollection', 'features': [
    {'type': 'Feature', 'properties': {'shape': 'regular pentagon', 'circumradius_m': round(r), 'margin_m': MARGIN_M},
     'geometry': mapping(tile)}]}))
print('pentagon: circumradius', round(r / 1000, 1), 'km · bounds', [round(v, 4) for v in tile.bounds])
