"""Shared coordinate systems and paths for the redesign pipeline."""
import json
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
