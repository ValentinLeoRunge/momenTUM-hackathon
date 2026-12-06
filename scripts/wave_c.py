import json
from math import ceil,sqrt
from shapely.geometry import shape
from baseline import out
f=json.loads((out/'extent.geojson').read_text())
g=shape(f['geometry'])
w,s,e,n=g.bounds
nside=ceil(sqrt((e-w)*111320*(n-s)*111320/400/850000))
area=dict(shapes_ref=f['properties']['ref'])
hazards=[h['name'] for h in json.loads((out/'hazards.json').read_text())]
official=json.loads((out/'boundary.geojson').read_text())['properties']['ref']
calls=[['export_grid',dict(area=area,cell_m=100,layers=['population','built_surface','building_height_100m']+hazards),'grid_100m']]
for i in range(nside):
    for j in range(nside):
        bbox=[w+i*(e-w)/nside-.0012,s+j*(n-s)/nside-.001,e-(nside-i-1)*(e-w)/nside+.0012,n-(nside-j-1)*(n-s)/nside+.001]
        calls.append(['export_grid',dict(area=dict(bbox=bbox),cell_m=20,layers=['elevation','slope','wildfire','flood_coast']),f'terrain_{i}_{j}'])
calls += [['read_sites',dict(sites_ref=official,layers=hazards+['solar_pvout','wind_speed_100m','greenness']),'sites'],['find_scenes',dict(point=list(g.centroid.coords[0]),start='2024-12-05',end='2026-12-05'),'s2_scene']]
calls +=[['export_features',dict(kind=k,area=area),k] for k in ['buildings','roads','waterways']]
print(json.dumps(calls))
