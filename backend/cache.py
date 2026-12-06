"""Collect block readings once per toolkit data version, with exact source paths."""
import asyncio
import hashlib
from pathlib import Path
from shapely import get_num_coordinates
from shapely.geometry import shape
from .geoio import BASE,CACHE,DATA,read,save

HAZARDS=[h['name'] for h in read(BASE/'hazards.json')]
QUALITY=['greenness','land_cover','tree_height','solar_pvout','wind_speed_100m','built_surface','distance_to:protected_areas','distance_to:waterways']

def load_cache():
    return read(CACHE/'blocks_baseline.json')

def batches(features):
    group=[]
    vertices=0
    for f in features:
        n=get_num_coordinates(shape(f['geometry']))
        if n>2000:raise ValueError(f"{f['id']} has too many vertices")
        if len(group)==50 or n+vertices>2000:
            yield group
            group=[];vertices=0
        group.append(f);vertices+=n
    if group:yield group

def metric_entries(site,receipt,i):
    metrics={}
    base=f'payload.sites.{i}'
    def add(name,v,path):
        if type(v) in (float,int):
            metrics[name]=dict(value=v,call_id=receipt,source_path=base+'.'+path)
    add('area_m2',site.get('area_m2'),'area_m2')
    for layer,stats in (site.get('values') or {}).items():
        if stats is None:
            metrics[layer]=dict(value=None,call_id=receipt,source_path=f'{base}.values.{layer}')
        if isinstance(stats,dict):
            for k in ('mean','min','max','value','km','p90'):
                add(layer+'.'+k,stats.get(k),f'values.{layer}.{k}')
            if not any(type(v) in (int,float) for v in stats.values()) and not stats.get('shares'):
                metrics[layer]=dict(value=stats,call_id=receipt,source_path=f'{base}.values.{layer}')
            for label,v in (stats.get('shares') or {}).items():
                add(layer+'.shares.'+label,v,f'values.{layer}.shares.{label}')
    for layer,stats in (site.get('exposure') or {}).items():
        if not stats.get('modelled'):
            metrics[layer+'.unavailable']=dict(value=stats,call_id=receipt,source_path=base+'.exposure.'+layer)
        for k in ('residents_in_zone','built_m2_in_zone','zone_share'):
            add(layer+'.'+k,stats.get(k),f'exposure.{layer}.{k}')
    return metrics

async def collect(client):
    blocks=read(DATA/'blocks.geojson')['features']
    signature=hashlib.sha256((DATA/'blocks.geojson').read_bytes()).hexdigest()
    version=read(Path('log/responses')/(read(BASE/'hazards.json')[0]['call_id']+'.json'))['data_version']
    if (CACHE/'blocks_baseline.json').exists():
        old=load_cache()
        if old.get('format')==2 and (old.get('geometry_sha256'),old.get('data_version'))==(signature,version):return old
    ref=None
    for group in batches(blocks):
        args={'features':group}
        if ref:args['append_to']=ref
        response=(await client.call('save_shapes',args))[-1]
        ref=response['payload']['ref']
    chosen=read(BASE/'numbers.json')['city.boundary_ref']['value']
    series=await asyncio.gather(*[client.call('read_sites',dict(sites_ref=ref,boundary_ref=chosen,layers=layers)) for layers in (HAZARDS+['population','slope'],QUALITY)])
    data={f['id']:{'centroid':list(shape(f['geometry']).centroid.coords[0]),'metrics':{}} for f in blocks}
    for pages in series:
        seen=set()
        for result in pages:
            for i,s in enumerate(result['payload']['sites']):
                ident=s['id']
                if ident in seen:raise ValueError(f'Duplicate block in toolkit pages: {ident}')
                seen.add(ident)
                data[ident]['metrics'].update(metric_entries(s,result['call_id'],i))
        if seen!=set(data):raise ValueError(f'Block reading incomplete: {len(seen)} of {len(data)}')
    output=dict(format=2,layers=HAZARDS+['population','slope']+QUALITY,data_version=version,geometry_sha256=signature,blocks_ref=ref,blocks=data)
    save(CACHE/'blocks_baseline.json',output)
    return output
