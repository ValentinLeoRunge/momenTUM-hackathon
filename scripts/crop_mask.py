"""Write twin/public/data/baseline/crop.geojson: the pentagon tile the map is cut to.

Start from the satellite rectangle and cut off the corner with the largest empty
triangle, one that stays clear of the mainland extent plus a margin. A rectangle
with one corner cut is a pentagon, so the whole map reads as one big tile and
every building, hazard zone and design stays on it.
Run: python scripts/crop_mask.py
"""
import json
from pathlib import Path

from pyproj import Transformer
from shapely.geometry import Polygon, mapping, shape
from shapely.ops import transform

ROOT = Path(__file__).resolve().parents[1] / 'twin/public/data/baseline'
MARGIN_M = 600
STEP_M = 250

raw = json.loads((ROOT / 'extent.geojson').read_text())
extent = shape((raw.get('features') or [raw])[0]['geometry'])
to_m = Transformer.from_crs(4326, 32719, always_xy=True).transform
to_deg = Transformer.from_crs(32719, 4326, always_xy=True).transform
keep = transform(to_m, extent).buffer(MARGIN_M)

# Work in degrees for the rectangle so the tile edges match the image edges exactly.
west, north = json.loads((ROOT / 'satellite.json').read_text())['coordinates'][0]
east, south = json.loads((ROOT / 'satellite.json').read_text())['coordinates'][2]
corners = {'NW': ((west, north), (1, -1)), 'NE': ((east, north), (-1, -1)),
           'SE': ((east, south), (-1, 1)), 'SW': ((west, south), (1, 1))}
width, height = east - west, north - south
best = (0.0, '', 0.0, 0.0)
for name, ((cx, cy), (sx, sy)) in corners.items():
    for i in range(1, 200):
        for j in range(1, 200):
            a, b = width * i / 200, height * j / 200
            if a * b <= best[0]:
                continue
            cut = Polygon([(cx, cy), (cx + sx * a, cy), (cx, cy + sy * b)])
            if not transform(to_m, cut).intersects(keep):
                best = (a * b, name, a, b)
_, name, a, b = best
(cx, cy), (sx, sy) = corners[name]
ring = []
for corner in ['NW', 'NE', 'SE', 'SW']:
    (x, y), _ = corners[corner]
    ring += [(cx, cy + sy * b), (cx + sx * a, cy)][::(1 if corner in ('NW', 'SE') else -1)] if corner == name else [(x, y)]
tile = Polygon(ring)
assert tile.is_valid and len(tile.exterior.coords) == 6 and transform(to_m, tile).contains(keep)
ROOT.joinpath('crop.geojson').write_text(json.dumps({'type': 'FeatureCollection', 'features': [
    {'type': 'Feature', 'properties': {'cut_corner': name, 'margin_m': MARGIN_M}, 'geometry': mapping(tile)}]}))
print('pentagon: cut', name, 'corner ·', round(a / width * 100), '% ×', round(b / height * 100), '% of the edges')
