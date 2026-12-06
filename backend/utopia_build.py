"""Materialize the active feature chain as reproducible browser assets."""
import gzip,math
from pathlib import Path
import numpy as np
import shapely
import rasterio
from shapely.affinity import translate
from shapely.geometry import shape,box,mapping
from .geoio import BASE,ROOT,read,save,collection,feature,metric,lonlat,extent,boundary
from .geometry import parts,validate_city_features

def slabs(block,target):
    area=metric(block)
    if not 0<target<=area.area:raise ValueError('Planned footprint must fit the housing block')
    xmin,ymin,xmax,ymax=area.bounds
    # Use parallel slabs separated by twelve metres. Fewer strips leave room for larger footprints.
    count=max(1,min(64,int((xmax-xmin)/26)))
    while count>1:
        width=(xmax-xmin-12*(count-1))/count
        if width>0:
            strips=shapely.union_all([box(xmin+i*(width+12),ymin,xmin+i*(width+12)+width,ymax) for i in range(count)])
            available=area.intersection(strips)
            if available.area>=target:break
        count-=1
    if count==1:available=area
    bottom,top=ymin,ymax
    for _ in range(46):
        mid=(bottom+top)/2
        if available.intersection(box(xmin,ymin,xmax,mid)).area<target:bottom=mid
        else:top=mid
    return sorted([lonlat(p) for p in parts(available.intersection(box(xmin,ymin,xmax,top))) if p.area>1e-8],key=lambda p:p.bounds)

def build_variant(folder,features,baseline_dir=None,terrain_path=None):
    folder=Path(folder);base=Path(baseline_dir or BASE)
    features=list(features.get('features',[]) if isinstance(features,dict) else features)
    features=sorted(features,key=lambda f:(f['properties'].get('round',0),str(f['properties'].get('intervention_id',f.get('id')))))
    validate_city_features(features)
    markers=[];seen=[];new=[];clears=[]
    shown=extent().intersection(boundary())
    for f in features:
        g=shape(f['geometry']);props=f['properties'];kind=props['effect_class'];ident=props.get('intervention_id',f.get('id'))
        if kind=='relocate_out':clears.append(g)
        point=g.interpolate(.5,normalized=True) if g.geom_type in ('LineString','MultiLineString') else g.representative_point()
        m=metric(point)
        original=m
        number=0
        while any(m.distance(prior)<10 for prior in seen):
            number+=1
            if number>256:
                m=original
                break
            angle=number*2.399963
            m=translate(original,11*math.sqrt(number)*math.cos(angle),11*math.sqrt(number)*math.sin(angle))
            if not shown.covers(lonlat(m)):
                m=original
        seen.append(m)
        markers.append(feature(ident,lonlat(m),{'intervention_id':ident,'round':props['round'],'effect_class':kind,'scored':props['scored'],'title':props.get('type',kind),'icon':props.get('design_kind',kind)}))
        if kind=='house':
            tags=props.get('zone_shares') or {}
            for i,slab in enumerate(slabs(g,props['built_m2'])):
                new.append(feature(f"{ident}-slab-{i}",slab,dict(src='design_input',round=props['round'],intervention_id=ident,h=props['height_m'],h_src='design_input',ground_m=None,**{'z_'+k:int(float(v)>=.5) for k,v in tags.items()})))
    if new:
        best=ROOT/'data/derived/terrain_best.tif'
        sources=[terrain_path] if terrain_path else [
            best,ROOT/'data/raw/terrain_20m.tif',ROOT/'data/derived/mainland_screening_100m.tif']
        pending=new.copy()
        for source in sources:
            if not pending or not Path(source).is_file():continue
            with rasterio.open(source) as ds:
                band=ds.descriptions.index('elevation')+1 if 'elevation' in ds.descriptions else 1
                coords=[shape(f['geometry']).representative_point().coords[0] for f in pending]
                samples=ds.sample(coords,indexes=band,masked=True)
                for f,v in zip(pending,samples):
                    if not np.ma.is_masked(v[0]) and np.isfinite(v[0]):
                        f['properties']['ground_m']=round(float(v[0]),1)
            pending=[f for f in pending if f['properties']['ground_m'] is None]
        if pending:raise ValueError('No terrain measurement at housing site')
    existing=read(base/'buildings.geojson')['features']
    all_count=len(existing)
    removed=[]
    if clears:
        centroids=shapely.centroid([shape(f['geometry']) for f in existing])
        covered=shapely.covers(shapely.union_all(clears),centroids)
        removed=[f for f,clear in zip(existing,covered) if clear]
        existing=[f for f,clear in zip(existing,covered) if not clear]
    for f in removed:f['properties'].update(src='removed',round=0,intervention_id=None)
    for f in existing:f['properties'].update(src='baseline',round=0,intervention_id=None)
    save(folder/'buildings.geojson',collection(existing+new))
    data=(folder/'buildings.geojson').read_bytes()
    (folder/'buildings.geojson.gz').write_bytes(gzip.compress(data,compresslevel=6,mtime=0))
    # Ghost footprints let the map show where homes were taken down.
    # Removal ghosts are a display layer: whole original buildings can straddle a clearance edge.
    # Keep their red geometry within the same fixed area as every design overlay.
    ghosts=[]
    ghost_area=shown.buffer(-1e-7)  # centimetre-scale inset avoids floating-point edge overhangs
    for f in removed:
        clipped=shapely.union_all(parts(shapely.make_valid(shape(f['geometry'])).intersection(ghost_area)))
        if not clipped.is_empty:
            ghosts.append(dict(f,geometry=mapping(clipped)))
    save(folder/'removed.geojson',collection(ghosts))
    save(folder/'interventions.geojson',collection(features))
    save(folder/'markers.geojson',collection(markers))
    return {'baseline':all_count,'cleared':all_count-len(existing),'new':len(new),'building_count':len(existing)+len(new),'markers':len(markers)}
