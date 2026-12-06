import numpy as np
import rasterio
from PIL import Image
with rasterio.open('data/raw/terrain_20m.tif') as ds:
    z=np.nan_to_num(ds.read(1),nan=0)
dy,dx=np.gradient(z,20)
shade=np.clip((.8-.46*dx+.42*dy)/np.sqrt(1+dx*dx+dy*dy),0,1)
im=Image.fromarray((shade*255).astype('uint8'))
im.thumbnail((900,700))
im.save('docs/qa/screenshots/terrain_hillshade.png')
