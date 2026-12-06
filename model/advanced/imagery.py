"""Build aligned, baseline-harmonized Sentinel-2 L2A tensors from public COGs."""
import argparse
from pathlib import Path

from concurrent.futures import ThreadPoolExecutor
import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling
import requests

from model import satellite as base

HERE = Path(__file__).resolve().parent
CACHE = HERE / 'cache'
ARCHIVE = 'S2B_19HBD_20190414_0_L2A'
STAC = 'https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/'
BANDS = {'blue': 1, 'green': 2, 'red': 3, 'rededge1': 4, 'rededge2': 5, 'rededge3': 6,
         'nir': 7, 'nir08': 8, 'swir16': 11, 'swir22': 12}
SSL_URL = ('https://hf.co/torchgeo/resnet18_sentinel2_all_moco/resolve/'
           '5b8cddc9a14f3844350b7f40b85bcd32aed75918/resnet18_sentinel2_all_moco-59bfdff9.pth')
SSL_SHA = '59bfdff99c7af41adfa2557e684ec59aec79f4cf6bb1a2e9714b802f08e2222e'
CLEAR = (2, 4, 5, 6, 7)
CHANGE_CLEAR = (4, 5, 6, 7)


def reflectance_parameters(item, asset):
    band = asset['raster:bands'][0]
    offset = band.get('offset', 0)
    # Earth Search marks COGs whose DN already has the BOA offset applied.
    if item['properties'].get('earthsearch:boa_offset_applied') is True:
        offset = 0
    return band['scale'], offset


def ssl_file(cache):
    path = cache / 'ssl4eo-resnet18.pth'
    if not path.exists():
        part = path.with_suffix('.part')
        try:
            with requests.get(SSL_URL, stream=True, timeout=(20, 90)) as response:
                response.raise_for_status()
                with part.open('wb') as stream:
                    for chunk in response.iter_content(1024 * 1024):
                        stream.write(chunk)
            if base.digest(part) != SSL_SHA:
                raise ValueError('SSL4EO pretrained weight checksum mismatch')
            part.replace(path)
        finally:
            part.unlink(missing_ok=True)
    if base.digest(path) != SSL_SHA:
        raise ValueError(f'Pretrained weight checksum mismatch: {path}')
    return path


def get_item(scene, cache):
    path = cache / f'{scene}.stac.json'
    if not path.exists():
        response = requests.get(STAC + scene, timeout=30)
        response.raise_for_status()
        base.write_json(path, response.json())
    item = base.read_json(path)
    if item['id'] != scene:
        raise ValueError(f'STAC response does not match {scene}')
    return item


def asset(root, name, item, shape, affine, crs):
    path = root / f'{name}.npy'
    if path.exists():
        return np.load(path, mmap_mode='r')
    desc = item['assets'][name]
    categorical = name == 'scl'
    dst = np.zeros(shape, dtype=np.uint8 if categorical else np.uint16)
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', GDAL_HTTP_TIMEOUT='45', GDAL_HTTP_MAX_RETRY='2'):
        with rasterio.open(desc['href']) as src:
            reproject(rasterio.band(src, 1), dst, dst_crs=crs, dst_transform=affine, dst_nodata=0,
                      resampling=Resampling.nearest if categorical else Resampling.bilinear)
    temp = path.with_suffix('.part')
    with temp.open('wb') as stream:
        np.save(stream, dst, allow_pickle=False)
    temp.replace(path)
    return dst


def scene(cache, key, shape, affine, crs):
    item = get_item(key, cache)
    root = cache / f'{key}-{shape[0]}-{shape[1]}-{int(affine.c)}-{int(affine.f)}'
    root.mkdir(exist_ok=True)
    names = [*BANDS, 'scl']
    with ThreadPoolExecutor(max_workers=4) as pool:
        data = list(pool.map(lambda name: asset(root, name, item, shape, affine, crs), names))
    scl = data[-1]
    usable = np.ones(shape, dtype=bool)
    cube = np.empty((len(BANDS), *shape), np.float32)
    receipt = dict(scene_id=key, stac=STAC + key, acquired_utc=item['properties']['datetime'],
                   processing_baseline=item['properties']['s2:processing_baseline'],
                   cog_boa_offset_applied=item['properties'].get('earthsearch:boa_offset_applied'), assets={})
    for i, name in enumerate(names):
        desc = item['assets'][name]
        record = dict(url=desc['href'], native=desc.get('raster:bands'),
                      window_sha256=base.digest(root / f'{name}.npy'))
        if name != 'scl':
            scale, offset = reflectance_parameters(item, desc)
            usable &= data[i] != 0
            cube[i] = np.clip(data[i] * scale + offset, 0, 1)
            record.update(scale=scale, offset=offset)
        receipt['assets'][name] = record
    cube[:, ~usable] = 0
    rgb = cube[[2, 1, 0]]
    display = np.rint(255 * np.minimum(rgb * 3.3, 1) ** .72).astype(np.uint8)
    return cube, scl, usable, display, receipt


def grid():
    _, valid, affine, crs = base.scene_crop(base.scene_file(base.RAW / 's2_scene.tif'))
    return valid, affine, crs


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=CACHE)
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    valid, tx, crs = grid()
    for key in (base.SCENE, ARCHIVE):
        _, scl, usable, _, record = scene(args.cache, key, valid.shape, tx, crs)
        print(key, record['acquired_utc'], 'clear mainland pixels:', int((valid & usable & np.isin(scl, CLEAR)).sum()), flush=True)
    print('Pretrained SSL4EO weights:', ssl_file(args.cache))
