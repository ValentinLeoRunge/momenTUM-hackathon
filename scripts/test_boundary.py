import json
from shapely.geometry import shape
from shapely import get_num_coordinates
from pyproj import Geod
from receipts import numbers,responses
from baseline import out,result

values=json.loads(numbers.read_text())
for key,item in values.items():
    value=json.loads((responses/(item['call_id']+'.json')).read_text())
    for bit in item['source'].split(': ',1)[1].split('.'):
        value=value[int(bit)] if isinstance(value,list) else value[bit]
    assert value==item['value'],key
for name in ('boundary','extent'):
    geom=shape(json.loads((out/(name+'.geojson')).read_text())['geometry'])
    assert geom.is_valid
    area=abs(Geod(ellps='WGS84').geometry_area_perimeter(geom)[0])/1e6
    expected=values['extent.area_km2' if name=='extent' else 'city.area_km2']['value']
    if name=='extent':
        assert get_num_coordinates(geom)<=2000 and abs(area/expected-1)<.05
    elif abs(area/expected-1)>.05:
        print(f'Official preview area {area:.1f} km² vs official {expected:.1f}; preview is display-only.')
assert values['city.residents_2025']['value']>=100000
assert values['lock.hazard_check.count']['value']>=2
assert {v['name'] for v in json.loads((out/'hazards.json').read_text())}=={v['name'] for v in result('list_layers')['payload']['layers'] if v['group']=='hazard' and v['in_zone_rule']}
