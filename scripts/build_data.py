"""Build static, georeferenced MapLibre assets in deterministic order."""
import json
import gzip
from collections import Counter
from pathlib import Path
import mercantile
import numpy as np
from PIL import Image
import rasterio
from rasterio.transform import from_bounds
from rasterio.warp import reproject,transform_bounds,Resampling
from rasterio.features import geometry_mask
from pyproj import Transformer
import shapely
from shapely.geometry import mapping,shape
from shapely.ops import transform
from receipts import manifest,write

raw=Path('data/raw')
out=Path('twin/public/data/baseline')
colors=dict(flood_river='#0072B2',flood_coast='#56B4E9',landslide='#8C510A',wildfire='#E69F00',quake_pga='#CC79A7',liquefaction='#CC79A7',hot_days='#F0E442')
extent=shape(json.loads((out/'extent.geojson').read_text())['geometry'])
proj=Transformer.from_crs(4326,3857,always_xy=True)
inv=Transformer.from_crs(3857,4326,always_xy=True)
polygon=transform(proj.transform,extent)
xm,ym,xM,yM=polygon.bounds
bounds=(xm-1000,ym-1000,xM+1000,yM+1000)
geo=transform_bounds(3857,4326,*bounds)
coords=[[geo[0],geo[3]],[geo[2],geo[3]],[geo[2],geo[1]],[geo[0],geo[1]]]
ids={Path(r['path']).stem:r['call_id'] for r in json.loads(manifest.read_text())}
def compact(path,value):
    path.write_text(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False))
def warp(src,index,limits,width,height,method=Resampling.nearest):
    data=np.zeros((height,width),dtype='float32')
    reproject(rasterio.band(src,index),data,dst_transform=from_bounds(*limits,width,height),dst_crs='EPSG:3857',src_nodata=src.nodata,dst_nodata=0,resampling=method)
    return np.nan_to_num(data)
def dims(w):
    return w,round(w*(bounds[3]-bounds[1])/(bounds[2]-bounds[0]))
def mask(w,h):
    return geometry_mask([mapping(polygon)],(h,w),from_bounds(*bounds,w,h),invert=True)
def rounded_coords(node,precision):
    if isinstance(node[0],(float,int)): return [round(x,precision) for x in node]
    return [rounded_coords(x,precision) for x in node]
def sample(src,key,x,y):
    rr,cc=rasterio.transform.rowcol(src.transform,x,y)
    return np.nan_to_num(src.read(src.descriptions.index(key)+1)[np.clip(rr,0,src.height-1),np.clip(cc,0,src.width-1)])
def zone_source(h,dem,grid):
    return (dem if h in ('wildfire','flood_coast') else grid), (h if h=='flood_coast' else h+':in_zone')

def build():
    if not (raw/'s2_scene.tif').exists():
        import subprocess,sys
        from baseline import result
        scene=result('find_scenes')
        subprocess.run([sys.executable,'scripts/fetch.py',scene['payload']['scene']['href'],str(raw/'s2_scene.tif'),'--call_id',scene['call_id'],'--tool','find_scenes'],check=True)
    with rasterio.open(raw/'terrain_20m.tif') as dem,rasterio.open(raw/'grid_100m.tif') as grid,rasterio.open(raw/'s2_scene.tif') as scene:
        terrain=out/'terrain'
        for tile in mercantile.tiles(*geo,zooms=list(range(9,15))):
            xyz=mercantile.xy_bounds(tile)
            h=warp(dem,1,xyz,256,256,Resampling.bilinear)
            v=np.rint((h+10000)*10).astype('uint32')
            rgb=np.stack([v>>16,(v>>8)&255,v&255],axis=-1).astype('uint8')
            path=terrain/str(tile.z)/str(tile.x)
            path.mkdir(parents=True,exist_ok=True)
            Image.fromarray(rgb).save(path/(str(tile.y)+'.png'))
        terrain_ids=sorted({v for k,v in ids.items() if k.startswith('terrain_')})
        write(terrain/'meta.json',dict(bounds=geo,extent=extent.bounds,minzoom=9,maxzoom=14,encoding='mapbox',source_call_ids=terrain_ids))
        w,h=dims(4096)
        rgb=np.stack([warp(scene,i,bounds,w,h,Resampling.bilinear) for i in (1,2,3)],axis=-1)
        rgb[~mask(w,h)]*=.5
        Image.fromarray(rgb.astype('uint8')).save(out/'satellite.jpg',quality=80)
        # The full scene supplies a muted geographic backdrop beyond the detailed extent.
        context_bounds=transform_bounds(scene.crs,3857,*scene.bounds)
        cx0,cy0,cx1,cy1=context_bounds
        w_context=1700
        h_context=round(w_context*(cy1-cy0)/(cx1-cx0))
        context=np.stack([warp(scene,i,context_bounds,w_context,h_context,Resampling.bilinear) for i in (1,2,3)],axis=-1)
        Image.fromarray((context*.48).astype('uint8')).save(out/'context.jpg',quality=75)
        cw,cs,ce,cn=transform_bounds(3857,4326,*context_bounds)
        write(out/'satellite.json',dict(coordinates=coords,context=[[cw,cn],[ce,cn],[ce,cs],[cw,cs]],call_id=ids['s2_scene']))
        hazards=json.loads((out/'hazards.json').read_text())
        index={}
        (out/'overlays').mkdir(exist_ok=True)
        for row in hazards:
            k=row['name']
            src,key=zone_source(k,dem,grid)
            cell=20 if src is dem else 100
            w,h=dims(round((bounds[2]-bounds[0])/cell))
            share=np.clip(warp(src,src.descriptions.index(key)+1,bounds,w,h),0,1)
            alpha=.7*share
            if k=='flood_river':
                depth=warp(src,src.descriptions.index(k)+1,bounds,w,h)
                alpha=share*(.35+.5*np.clip(depth/3,0,1))
            color=colors.get(k,'#009E73')
            rgba=np.empty((h,w,4),dtype='uint8')
            rgba[:,:,:3]=tuple(bytes.fromhex(color[1:]))
            rgba[:,:,3]=np.rint(alpha*mask(w,h)*255)
            file='overlays/'+k+'.png'
            Image.fromarray(rgba).save(out/file)
            index[k]=dict(file=file,coordinates=coords,source_layer=key,cell_m=cell,call_id=terrain_ids if src is dem else ids['grid_100m'],color=color)
        write(out/'overlays/index.json',index)
        footprints=json.loads((raw/'buildings.geojson').read_text())['features']
        footprints.sort(key=lambda f:f['id'])
        centroids=shapely.centroid([shape(f['geometry']) for f in footprints])
        kept=shapely.covers(extent,centroids)
        footprints=[f for f,yes in zip(footprints,kept) if yes]
        x,y=shapely.get_x(centroids[kept]),shapely.get_y(centroids[kept])
        ground=sample(dem,'elevation',x,y)
        ghsl=sample(grid,'building_height_100m',x,y)
        tags={k:sample(*zone_source(k,dem,grid),x,y)>=.5 for k in index}
        heights=Counter()
        for i,f in enumerate(footprints):
            height=f['properties'].get('height_m') or 0
            source='footprint'
            if height<=0:
                height=ghsl[i] if ghsl[i]>0 else 6
                source='ghsl_100m' if ghsl[i]>0 else 'default_6m'
            heights[source]+=1
            f['properties']=dict(h=max(.1,round(float(height),1)),h_src=source,ground_m=round(float(ground[i]),1))
            f['properties'].update({'z_'+k:int(arr[i]) for k,arr in tags.items()})
            f['geometry']['coordinates']=rounded_coords(f['geometry']['coordinates'],6)
        path=out/'buildings.geojson'
        compact(path,dict(type='FeatureCollection',features=footprints))
        if path.stat().st_size>30_000_000:
            for f in footprints:f['geometry']['coordinates']=rounded_coords(f['geometry']['coordinates'],5)
            compact(path,dict(type='FeatureCollection',features=footprints))
        # Fetch the gzip representation to preserve IDs and footprints within the wire budget.
        (out/'buildings.geojson.gz').write_bytes(gzip.compress(path.read_bytes(),compresslevel=6,mtime=0))
        write(out/'stats.json',dict(display_only=True,height_sources=heights,building_count=len(footprints),tagged={k:int(v.sum()) for k,v in tags.items()}))
        # Locate named-by-function views from maxima in the mainland grid.
        density=grid.read(grid.descriptions.index('population')+1)
        valid=np.isfinite(density) & (density>0)
        yy,xx=np.indices(density.shape)
        views=[]
        def view(id,label,eligible):
            eligible=eligible & valid
            for v in views:
                r,c=grid.index(*v['center'])
                eligible &= (yy-r)**2+(xx-c)**2>25**2
            if eligible.any():
                row,col=np.unravel_index(np.argmax(np.where(eligible,density,-1)),density.shape)
                views.append(dict(id=id,label=label,center=grid.xy(row,col),zoom=15.1))
        for k,label in [('flood_coast','Coastal exposure'),('landslide','Landslide zone'),('wildfire','Wildland edge')]:
            z=grid.read(grid.descriptions.index(k if k=='flood_coast' else k+':in_zone')+1)
            view(k,label,z>=.5)
        view('western','Western hills',xx<np.quantile(xx[valid],.2))
        write(out/'views.json',views)
    for kind in ['roads','waterways']:
        features=json.loads((raw/(kind+'.geojson')).read_text())['features']
        kept=[]
        for f in sorted(features,key=lambda f:f['id']):
            g=shape(f['geometry']).intersection(extent)
            if not g.is_empty and g.geom_type in ('LineString','MultiLineString'):
                kept.append(dict(type='Feature',id=f['id'],properties={'class':f['properties'].get('class')},geometry=mapping(g)))
        compact(out/(kind+'.geojson'),dict(type='FeatureCollection',features=kept))
if __name__=='__main__':
    import argparse,sys
    parser=argparse.ArgumentParser()
    parser.add_argument('--variant',choices=['baseline','utopia'],default='baseline')
    parser.add_argument('--utopia')
    args=parser.parse_args()
    if args.variant=='baseline':
        build()
    else:
        import shutil
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        from backend.files import load
        from backend.ledger import baseline
        from backend.rounds import rebuild
        from backend.store import Store,valid_slug
        store=Store()
        slug=args.utopia if args.utopia=='_draft' else valid_slug(args.utopia)
        folder=store.root/slug
        with store.lease(),store.staging() as staged:
            shutil.copytree(folder,staged,dirs_exist_ok=True)
            state=load(staged/'state.json')
            head=state['head']
            features=[f for f in load(staged/'interventions.geojson')['features']
                      if f['properties']['round']<=head]
            ledger=state['rounds'][head-1]['ledger'] if head else baseline()
            rebuild(staged,state,features,ledger,load(staged/'issues.json'),load(staged/'numbers.json'))
            store.validate(staged)
            store.replace(staged,folder)
