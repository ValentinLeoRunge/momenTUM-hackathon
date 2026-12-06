import json
from pathlib import Path
from shapely import make_valid, get_num_coordinates
from shapely.geometry import shape, mapping
from pyproj import Geod
from receipts import rows, responses, write

raw=Path('data/raw')
out=Path('twin/public/data/baseline')
calls={r['tool']:r for r in rows()}
def result(tool):
    return json.loads((responses/calls[tool]['response']).read_text())
place=result('find_place')['payload']['candidates'][0]
outline=shape(place['preview'])
def feature(geom, props):
    return dict(type='Feature',geometry=mapping(geom),properties=props)
write(raw/'boundary_official.geojson',feature(outline,dict(ref=place['ref'],call_id=calls['find_place']['call_id'],detail='preview')))
parts=list(outline.geoms)
geod=Geod(ellps='WGS84')
for geom in parts:
    print(abs(geod.geometry_area_perimeter(geom)[0])/1e6, geom.centroid.wkt)
main=make_valid(max(parts,key=lambda g:g.area)).simplify(.0002)
assert get_num_coordinates(main)<=2000
write(raw/'boundary_mainland.geojson',dict(feature(main,{}),id='valparaiso_mainland'))
layers=result('list_layers')['payload']['layers']
fields='name title worst_case grain_m in_zone_rule comparison scenario years'.split()
write(out/'hazards.json',[dict({k:v[k] for k in fields},call_id=calls['list_layers']['call_id']) for v in layers if v['in_zone_rule'] and v['group']=='hazard'])
cols='name group unit grain_m worst_case in_zone_rule comparison licence'.split()
Path('docs/layers.md').write_text('# PangeAI layer catalogue\n\nReceipt '+calls['list_layers']['call_id']+'\n\n|'+'|'.join(cols)+'|\n|'+'|'.join(['---']*len(cols))+'|\n'+''.join('|'+'|'.join(str(v.get(k) or '—').replace('|','/') for k in cols)+'|\n' for v in layers))
