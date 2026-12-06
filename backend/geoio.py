"""Shared coordinate systems and paths for the redesign pipeline."""
import json
from functools import lru_cache
from pathlib import Path
from pyproj import Transformer
from shapely.geometry import mapping, shape
from shapely.ops import transform

ROOT=Path(__file__).resolve().parent.parent
DATA=ROOT/'data/derived'
BASE=ROOT/'twin/public/data/baseline'
VARIANTS=BASE.parent/'utopias'
CACHE=VARIANTS/'_cache'
LL_TO_M=Transformer.from_crs(4326,32719,always_xy=True)
M_TO_LL=Transformer.from_crs(32719,4326,always_xy=True)

def metric(g): return transform(LL_TO_M.transform,g)
def lonlat(g): return transform(M_TO_LL.transform,g)
def read(path): return json.loads(Path(path).read_text())
def save(path, value):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n')

def collection(features): return {'type':'FeatureCollection','features':list(features)}
def feature(ident, geom, properties=None):
    return dict(type='Feature',id=str(ident),geometry=mapping(geom),properties=properties or {})
def boundary(): return shape(read(DATA/'official_detailed.geojson')['geometry'])

def extent():
    """The mainland area the twin renders with buildings and terrain."""
    data=read(BASE/'extent.geojson')
    return shape(data['features'][0]['geometry'] if 'features' in data else data.get('geometry',data))

# PangeAI grades against its own copy of the official boundary, whose coastline differs from the
# OSM outline by up to ~30 m: shapes drawn to the local shore come back outside_boundary and the
# round is rejected. Probes showed a 30 m inset clears it; 50 m leaves a margin.
BOUNDARY_MARGIN_M=50

@lru_cache(maxsize=1)
def design_area():
    """Changes must stay where the twin can show them: the municipality within the rendered extent,
    inset by BOUNDARY_MARGIN_M so PangeAI's boundary check agrees with the local one."""
    from shapely import make_valid
    area=make_valid(boundary().intersection(extent()))
    return make_valid(lonlat(metric(area).buffer(-BOUNDARY_MARGIN_M)))

def inside_design_area(geom,area=None,share=.5):
    """True when at least *share* of a lon/lat polygon lies inside the design area."""
    area=design_area() if area is None else area
    if geom.is_empty or not geom.intersects(area):return False
    return geom.intersection(area).area>=share*geom.area
