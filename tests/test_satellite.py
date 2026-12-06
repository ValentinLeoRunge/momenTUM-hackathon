import json

import numpy as np
from PIL import Image
from pyproj import Transformer
import pytest
import rasterio
from shapely.geometry import Point, shape

satellite = pytest.importorskip('model.satellite', exc_type=ModuleNotFoundError)


def test_holdout_has_buffer_and_excludes_nodata():
    size = satellite.BLOCK * 4
    valid = np.ones((size, size), dtype=bool)
    valid[20, 20] = False
    train, test = satellite.split_masks(valid.shape, valid)
    assert not np.any(train & test)
    assert not train[20, 20] and not test[20, 20]
    assert test[21, 21] and train[21, satellite.BLOCK + 21]
    for line in range(satellite.BLOCK, size, satellite.BLOCK):
        lo, hi = line - satellite.BUFFER, line + satellite.BUFFER
        assert not np.any((train | test)[:, lo:hi])
        assert not np.any((train | test)[lo:hi, :])


def test_published_finds_match_held_out_pixels_and_source_zones():
    results = satellite.HERE / 'results'
    finds = json.loads((results / 'finds.geojson').read_text())['features']
    receipts = json.loads((results / 'receipts.json').read_text())
    assert next(n['value'] for n in receipts['numbers'] if n['output'].startswith('finds.geojson feature count')) == len(finds)
    boundary = shape(json.loads((satellite.RAW / 'boundary_mainland.geojson').read_text())['geometry'])
    assert len(finds) >= 10
    assert all(f['properties']['class_name'] == 'building' for f in finds[:10])
    with rasterio.open(results / 'predictions.tif') as pred, \
            rasterio.open(satellite.RAW / 'grid_100m.tif') as grid, \
            rasterio.open(satellite.RAW / 'terrain_20m.tif') as terrain:
        assert pred.descriptions == satellite.CLASSES
        train, test = satellite.split_masks(pred.shape, pred.dataset_mask() != 0)
        project = Transformer.from_crs('EPSG:4326', pred.crs, always_xy=True).transform
        positions = []
        for feature in finds:
            lon, lat = feature['geometry']['coordinates']
            assert boundary.covers(Point(lon, lat))
            row, col = pred.index(*project(lon, lat))
            assert test[row, col] and not train[row, col]
            assert all((row - y) ** 2 + (col - x) ** 2 >= 20 ** 2 for y, x in positions)
            positions.append((row, col))
            props = feature['properties']
            band = pred.descriptions.index(props['class_name']) + 1
            center = pred.read(band, window=rasterio.windows.Window(col, row, 1, 1))[0, 0]
            assert abs(int(center) / 100 - props['confidence']) <= .0051
            assert props['hazard'] == props['hazards'][0]['layer']
            for hit in props['hazards']:
                hazard = hit['layer']
                source = terrain if hazard in ('wildfire', 'flood_coast') else grid
                key = hazard if hazard == 'flood_coast' else hazard + ':in_zone'
                assert str(satellite.ROOT / hit['source_file']) == source.name
                assert key == hit['source_band']
                share = next(source.sample([(lon, lat)], indexes=source.descriptions.index(key) + 1))[0]
                assert share == hit['share'] and share >= satellite.ZONE_THRESHOLD
            with Image.open(results / props['chip']) as chip:
                assert chip.size == (334, 165)
                chip.verify()
