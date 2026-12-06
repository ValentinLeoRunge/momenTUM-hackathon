import hashlib,json,random,sys
from pathlib import Path
import mercantile
import numpy as np
from PIL import Image
import rasterio
from shapely.geometry import shape
sys.path.insert(0,str(Path('scripts').resolve()))
from build_data import out,build,colors

def hashes():
    return {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file()}

def test_rebuild():
    before=hashes()
    build()
    assert before==hashes()

def test_assets():
    features=json.loads((out/'buildings.geojson').read_text())['features']
    stats=json.loads((out/'stats.json').read_text())
    assert all(f['properties']['h']>0 and f['properties']['h_src'] in ('footprint','ghsl_100m','default_6m') for f in features)
    assert sum(stats['height_sources'].values())==len(features)
    with rasterio.open('data/raw/terrain_20m.tif') as dem:
        for f in random.Random(42).sample(features,5):
            p=shape(f['geometry']).centroid
            t=mercantile.tile(p.x,p.y,14)
            xmin,ymin,xmax,ymax=mercantile.xy_bounds(t)
            x,y=mercantile.xy(p.x,p.y)
            im=Image.open(out/f'terrain/{t.z}/{t.x}/{t.y}.png')
            r,g,b=im.getpixel((int(256*(x-xmin)/(xmax-xmin)),int(256*(ymax-y)/(ymax-ymin))))
            expected=next(dem.sample([(p.x,p.y)],indexes=1))[0]
            assert abs((r*65536+g*256+b)/10-10000-expected)<=3
    idx=json.loads((out/'overlays/index.json').read_text())
    assert set(idx)=={v['name'] for v in json.loads((out/'hazards.json').read_text())}
    assert all((out/v['file']).exists() for v in idx.values())

def test_color_distances():
    def lab(color):
        rgb=np.array(list(bytes.fromhex(color[1:])))/255
        rgb=np.where(rgb>.04045,((rgb+.055)/1.055)**2.4,rgb/12.92)
        xyz=np.array([[.4124564,.3575761,.1804375],[.2126729,.7151522,.072175],[.0193339,.119192,.9503041]])@rgb/[.95047,1,1.08883]
        x,y,z=np.where(xyz>(6/29)**3,np.cbrt(xyz),xyz/(3*(6/29)**2)+4/29)
        return np.array([116*y-16,500*(x-y),200*(y-z)])
    from itertools import combinations
    assert all(np.linalg.norm(lab(a)-lab(b))>=20 for a,b in combinations(set(colors.values())|{'#D7191C'},2))
