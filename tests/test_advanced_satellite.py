import json

import numpy as np
from PIL import Image
import pytest
import rasterio
from rasterio.features import geometry_mask
from rasterio.warp import transform_geom
from shapely.geometry import shape
import torch

from model import satellite as base
from model.advanced import imagery, publish, train
from model.advanced.network import CLASSES, SentinelUNet


def test_dont_apply_boa_offset_twice():
    asset = {'raster:bands': [{'scale': .0001, 'offset': -.1}]}
    item = {'properties': {'earthsearch:boa_offset_applied': True}}
    assert imagery.reflectance_parameters(item, asset) == (.0001, 0)
    item['properties']['earthsearch:boa_offset_applied'] = False
    assert imagery.reflectance_parameters(item, asset) == (.0001, -.1)


def test_disjoint_spatial_folds_and_tensor_shape():
    shape = (base.BLOCK * 6, base.BLOCK * 7)
    available = np.ones(shape, bool)
    test_sum = np.zeros(shape, dtype='int8')
    for fold in range(train.N_FOLDS):
        fitting, calibration, holdout = train.masks(shape, available, fold)
        assert not np.any(fitting & calibration | fitting & holdout | calibration & holdout)
        assert all(m.any() for m in (fitting, calibration, holdout))
        test_sum += holdout
    _, core, _ = train.block_grid(shape)
    np.testing.assert_array_equal(test_sum, core)
    example = torch.zeros((2, 10, 33, 35))
    with torch.inference_mode():
        y = SentinelUNet().eval()(example)
    assert y.shape == (2, len(CLASSES), 33, 35)
    assert torch.isfinite(y).all()


def test_paired_transition_respects_mask_and_spectral_evidence():
    early = np.zeros((5, 4, 5), np.float32)
    late = np.zeros_like(early)
    early[2] = .9
    late[0] = .9
    late[4] = .8
    ndvi_drop = np.full((4, 5), .30)
    ndbi_rise = np.full((4, 5), .12)
    clear = np.ones((4, 5), bool)
    clear[1, 1] = False
    ndvi_drop[0, 0] = ndbi_rise[0, 0] = 0
    late[3, 2, 2] = 1
    changed = publish.temporal_scores(early, late, clear, (ndvi_drop, ndbi_rise))
    assert np.all(changed[:, 0, 0] == 0)
    assert np.all(changed[:, 1, 1] == 0)
    assert np.all(changed[:, 2, 2] == 0)
    assert np.all(changed[:, 3, 3] > .7)


def test_change_joins_nearby_large_support_without_adding_cells():
    eligible = np.zeros((60, 60), bool)
    eligible[1:25, 1:25] = True
    eligible[1:25, 28:50] = True
    eligible[45:55, 45:55] = True
    labels, n = publish.connected_support(eligible, publish.CHANGE_JOIN_RADIUS)
    assert n == 2
    assert labels[1, 1] == labels[1, 28] != labels[45, 45]
    np.testing.assert_array_equal(labels > 0, eligible)


def test_advanced_artifacts_are_aligned_and_receipted():
    output = train.OUTPUT
    doc = base.read_json(output / 'receipts.json')
    metrics = base.read_json(output / 'metrics.json')
    assert {f['fold'] for f in metrics['fold_metrics']} == {1, 2, 3, 4}
    assert all(len(f['calibration_thresholds']) == len(CLASSES) for f in metrics['fold_metrics'])
    assert set(metrics['same_holdout_comparison']) == set(base.CLASSES)
    finds = base.read_json(output / 'finds.geojson')['features']
    assert 0 < len(finds) == doc['counts']['polygons'] <= publish.FIND_LIMIT
    assert set(doc['counts']['by_class']) <= set(publish.STYLES)
    for i in range(1, train.N_FOLDS + 1):
        bundle = torch.load(output / f'fold-{i}.pt', weights_only=True, map_location='cpu')
        SentinelUNet().load_state_dict(bundle['state'])
        assert len(bundle['calibration']) == len(CLASSES)
    with rasterio.open(output / 'segmentation.tif') as seg, rasterio.open(output / 'change.tif') as change:
        assert (seg.shape, seg.transform, seg.crs) == (change.shape, change.transform, change.crs)
        assert seg.descriptions[:len(CLASSES)] == CLASSES
        assert change.descriptions[:len(publish.TRANSITIONS)] == publish.TRANSITIONS
        assert seg.nodata == change.nodata == publish.NODATA
        assert seg.scales == (1 / publish.SCALE,) * seg.count
        valid = seg.read_masks(1) > 0
        temporal = change.read_masks(1) > 0
        assert not np.any(temporal & ~valid)
        _, core, _ = train.block_grid(seg.shape)
        assert not np.any(valid & ~core)
        zones = base.hazard_bands(valid, seg.transform, seg.crs)
        city = shape(transform_geom('EPSG:4326', seg.crs,
                                    base.read_json(base.RAW / 'boundary_mainland.geojson')['geometry']))
        scores = dict(zip(seg.descriptions, seg.read()))
        scores.update(zip(change.descriptions, change.read()))
        gallery = (output.parent / 'JUDGES.md').read_text()
        for f in finds:
            p = f['properties']
            geographic = transform_geom('EPSG:4326', seg.crs, f['geometry'])
            polygon = shape(geographic)
            assert polygon.is_valid and city.buffer(.01).covers(polygon)
            assert abs(polygon.area - p['area_m2']) < 1
            pixels = geometry_mask([geographic], seg.shape, seg.transform, invert=True)
            assert pixels.sum() == p['native_pixels'] >= 30
            assert p['held_out'] is True
            assert p['primary_scenario'] != 'the map'
            assert p['score_mean'] >= .9 and p['uncertainty_std'] < .1
            kind = p['class_name']
            band = 'vegetated_land' if kind == publish.OPEN_SPACE else kind
            assert np.all((temporal if kind in publish.TRANSITIONS else valid)[pixels])
            assert np.all(scores[band][pixels] >= .9 * publish.SCALE)
            assert np.all(scores[f'{band}_dropout_sd'][pixels] <= .1 * publish.SCALE)
            evidence = next(h for h in p['hazards'] if h['layer'] == p['primary_hazard'])
            share = zones[evidence['layer']][pixels]
            assert evidence['source_file'] == base.hazard_file(evidence['layer'])
            assert evidence['source_band'] == base.hazard_band_name(evidence['layer'])
            assert np.count_nonzero(share >= base.ZONE_THRESHOLD) == evidence['zone_pixels']
            assert evidence['zone_fraction'] >= publish.MIN_ZONE_OVERLAP
            assert p['rank_score'] == pytest.approx(p['score_mean'] * evidence['priority'])
            assert f"(results/{p['chip']})" in gallery
            with Image.open(output / p['chip']) as chip:
                assert chip.size == (776, 278)
                chip.verify()
    html = (output / 'judge.html').read_text()
    payload = json.loads(html.split('id="payload" type="application/json">', 1)[1].split('</script>', 1)[0])
    assert len(payload['regions']) == len(finds)
    assert [r['id'] for r in payload['regions']] == [f['id'] for f in finds]
    assert all(payload['dates'][year].startswith('data:image/webp;base64,') for year in ('2019', '2026'))
