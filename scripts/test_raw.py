import json
from pathlib import Path
import numpy as np
import rasterio
from shapely.geometry import shape,box
from rasterio.warp import transform_bounds
from baseline import out,result
from receipts import manifest
g=shape(json.loads((out/'extent.geojson').read_text())['geometry'])
ref=json.loads((out/'extent.geojson').read_text())['properties']['ref']
check=result('check_city',ref)['payload']
for r in json.loads(manifest.read_text()):
    p=Path(r['path'])
    if p.suffix=='.geojson':
        features=json.loads(p.read_text())['features']
        assert features and any(shape(f['geometry']).intersects(g) for f in features)
    else:
        with rasterio.open(p) as src:
            bounds=box(*transform_bounds(src.crs,'EPSG:4326',*src.bounds))
            assert bounds.intersects(g) if p.name.startswith('terrain_') else bounds.buffer(.001).covers(g)
with rasterio.open('data/raw/grid_100m.tif') as src:
    band=lambda k: src.read(src.descriptions.index(k)+1,masked=True).filled(0)
    pop=band('population')
    assert abs(pop.sum()/check['population_2025']-1)<.005
    print('Mainland raster population',pop.sum())
    for hazard in check['hazards']:
        k=hazard['layer']
        got=float((pop*band(k if k=='flood_coast' else k+':in_zone')).sum())
        expected=hazard['residents_in_zone']
        print(k,round(got),round(expected))
        if k!='flood_coast': assert abs(got-expected)<=max(50,.01*expected),k
