import json
from pathlib import Path
import rasterio
from rasterio.merge import merge
from receipts import write
raw=Path('data/raw')
parts=[rasterio.open(p) for p in sorted(raw.glob('terrain_?_?.tif'))]
assert len(parts)==4 and all(s.descriptions==parts[0].descriptions for s in parts)
data,transform=merge(parts)
profile=parts[0].profile
profile.update(transform=transform,width=data.shape[-1],height=data.shape[-2],compress='deflate',tiled=True,blockxsize=256,blockysize=256)
with rasterio.open(raw/'terrain_20m.tif','w',**profile) as dest:
    dest.write(data)
    dest.descriptions=parts[0].descriptions
for src in parts: src.close()
for name in ('terrain_20m','grid_100m'):
    with rasterio.open(raw/(name+'.tif')) as src: write(raw/(name+'.bands.json'),src.descriptions)
