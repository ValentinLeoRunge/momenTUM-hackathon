import json
import subprocess
from pathlib import Path
from receipts import rows,responses,write
from shapely.geometry import mapping,shape
from shapely import make_valid

raw=Path('data/raw')
out=Path('twin/public/data/baseline')
log=rows()
def result(name, ref=None):
    r=next(r for r in log if r['tool']==name and r['call_id'] and (not ref or r['args'].get('boundary_ref')==ref))
    return json.loads((responses/r['response']).read_text())
def number(key, doc, tool, path, unit):
    v=doc
    for p in path.split('.'):
        v=v[int(p)] if isinstance(v,list) else v[p]
    subprocess.run(['python3','scripts/set_number.py',key,'--value',json.dumps(v),'--unit',unit,'--call_id',doc['call_id'],'--source',tool+': '+path],check=True)
if __name__=='__main__':
    place=result('find_place')
    saved=result('save_shapes')
    official=place['payload']['candidates'][0]['ref']
    extent=saved['payload']['ref']
    city=result('check_city',official)
    mainland=result('check_city',extent)
    assert city['payload']['population_2025']!=mainland['payload']['population_2025']
    for src,target,ref,receipt in [('boundary_official','boundary',official,place),('boundary_mainland','extent',extent,saved)]:
        f=json.loads((raw/(src+'.geojson')).read_text())
        f['properties'].update(ref=ref,call_id=receipt['call_id'])
        f['geometry']=mapping(make_valid(shape(f['geometry'])))
        write(out/(target+'.geojson'),f)
    for key,doc,tool,path,unit in [('city.boundary_ref',place,'find_place','payload.candidates.0.ref','ref'),('city.area_km2',place,'find_place','payload.candidates.0.area_km2','km²'),('city.residents_2025',city,'check_city','payload.population_2025','people'),('extent.residents_2025',mainland,'check_city','payload.population_2025','people'),('extent.official_cover',mainland,'check_city','payload.official_cover','fraction'),('extent.area_km2',saved,'save_shapes','payload.area_km2','km²'),('city.green_land',city,'check_city','payload.land_today.green_ha','ha'),('city.carbon',city,'check_city','payload.land_today.biomass_carbon_t','t C')]:
        number(key,doc,tool,path,unit)
    for group in ['population_check','hazard_check']:
        for k in city['payload'][group]:
            number('lock.'+group+'.'+k,city,'check_city','payload.'+group+'.'+k,'')
    for i,h in enumerate(city['payload']['hazards']):
        for src,dst,unit in [('residents_in_zone','residents_in_zone','people'),('built_m2_in_zone','built_m2_in_zone','m²'),('zone_share','share','area fraction'),('meets_threshold','counts',''),('city_wide','city_wide','')]:
            number('hazard.'+h['layer']+'.'+dst,city,'check_city',f'payload.hazards.{i}.{src}',unit)
    decision=f"""# Boundary decision

Official scoring boundary `{official}` (receipt `{city['call_id']}`) includes {city['payload']['population_2025']:,.0f} residents. The rendered mainland preview `{extent}` (receipt `{mainland['call_id']}`) includes {mainland['payload']['population_2025']:,.0f}. Official cover is {mainland['payload']['official_cover']:.2%}. The preview cuts through developed land. The map uses the mainland extent, and every city counter refers to the full official comuna. The official display outline is also a simplified preview.

| Hazard | Official residents in zone |
|---|---:|
"""
    for h in city['payload']['hazards']:
        decision+=f"| {h['layer']} | {h['residents_in_zone']:,.0f} |\n"
    Path('docs/decisions.md').write_text(decision)
