from baseline import result, number, out
from receipts import write
doc=result('list_layers')
used=set('elevation slope population built_surface building_height_100m buildings roads waterways scene greenness solar_pvout wind_speed_100m'.split())
licences=set()
for i,layer in enumerate(doc['payload']['layers']):
    if layer['name'] in used or layer.get('in_zone_rule'):
        licences.add(layer['licence'])
    if layer.get('in_zone_rule'):
        number('hazard.'+layer['name']+'.grain_m',doc,'list_layers',f'payload.layers.{i}.grain_m','m')
write(out/'licences.json',sorted(licences))
