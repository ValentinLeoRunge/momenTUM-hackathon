"""Cut and merge population-grid-aligned blocks covering the full official comuna."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import math
import rasterio
import numpy as np
from shapely import get_num_coordinates, make_valid, union_all
from shapely.geometry import Polygon, MultiPolygon, box, shape
from backend.geoio import DATA, feature, collection, save, read, boundary

def polygonal(g):
    if g.geom_type in ('Polygon','MultiPolygon'): return g
    return union_all([p for p in getattr(g,'geoms',[]) if p.geom_type in ('Polygon','MultiPolygon')])

def build_blocks(max_blocks=200):
    with rasterio.open(DATA/'mainland_screening_100m.tif') as src:
        pop=np.nan_to_num(src.read(src.descriptions.index('population')+1))
        transform=src.transform
    scale=5
    groups={}
    for part in boundary().simplify(.00002, preserve_topology=True).geoms:
        x0,y0,x1,y1=part.bounds
        c0,r0=(~transform)*(x0,y1)
        c1,r1=(~transform)*(x1,y0)
        for row in range(math.floor(r0/scale),math.ceil(r1/scale)):
            for col in range(math.floor(c0/scale),math.ceil(c1/scale)):
                x0,y1=transform*(scale*col,scale*row)
                x1,y0=transform*(scale*(col+1),scale*(row+1))
                g=polygonal(part.intersection(box(x0,y0,x1,y1)))
                if not g.is_empty and g.area>1e-12:
                    groups.setdefault((0,col,row),[]).append(g)
    # Merge least-populated adjacent sibling groups, preserving detail in dense neighborhoods.
    groups={k:union_all(v) for k,v in groups.items()}
    def population(key):
        level,col,row=key; size=scale*(2**level); r=row*size; c=col*size
        return pop[max(0,r):max(0,r+size),max(0,c):max(0,c+size)].sum(dtype='float64') if r<pop.shape[0] and c<pop.shape[1] else 0.
    while len(groups)>max_blocks:
        parents={}
        for level,col,row in groups:
            parents.setdefault((level+1,col//2,row//2),[]).append((level,col,row))
        # Promote lone children as necessary; disjoint leaves remain disjoint.
        options=[(population(parent),parent,children) for parent,children in parents.items() if len(children)>1 and parent not in groups]
        if not options: raise ValueError('No adjoining blocks available to merge')
        _,parent,children=min(options,key=lambda item:(item[0],item[1]))
        groups[parent]=union_all([groups.pop(k) for k in children])
    out=[]
    for (level,col,row),g in sorted(groups.items()):
        g=polygonal(make_valid(g))
        if get_num_coordinates(g)>1800:
            tolerance=.000005
            while get_num_coordinates(g)>1800:
                g=g.simplify(tolerance,preserve_topology=True)
                tolerance*=2
        ident=f'b_{col*(2**level)}_{row*(2**level)}'
        out.append(feature(ident,g))
    assert len({f['id'] for f in out})==len(out)
    return collection(sorted(out,key=lambda f:f['id']))

if __name__=='__main__':
    save(DATA/'blocks.geojson',build_blocks())
