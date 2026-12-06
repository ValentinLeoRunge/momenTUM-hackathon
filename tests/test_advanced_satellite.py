import csv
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
from model.advanced import audit, headline, imagery, publish, train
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


def test_water_blocks_all_find_classes_and_ndvi_clips_settlement():
    grid = (100, 100)
    bands = np.zeros((10, *grid), np.float32)
    scl = np.full(grid, 5, dtype=np.uint8)
    scl[50, 51] = 6
    bands[1, 51, 50] = .2
    bands[1, 50, 49] = .2
    bands[8, 50, 49] = .3
    held = np.ones(grid, bool)
    water = publish.scene_water(bands, scl, held)
    assert water[50, 51] and water[51, 50] and not water[50, 49]
    mean = np.zeros((5, *grid), np.float32)
    mean[0] = 1
    changes = np.ones((2, *grid), np.float32)
    ndvi = np.zeros(grid, dtype=np.float32)
    ndvi[50, 50] = .8
    candidates = publish.candidate_maps(mean, mean, changes, changes, held, held, water, ndvi)
    assert all(not use[water].any() for _, _, use in candidates.values())
    assert candidates['building'][2][50, 50]
    assert not candidates['populated_built_area'][2][50, 50]


def test_open_space_requires_developed_support_on_each_side():
    built = np.ones((100, 100), bool)
    built[46:54, 46:54] = False
    assert publish.surrounded_by_development(built)[50, 50]
    built[:50, :] = False
    assert not publish.surrounded_by_development(built)[50, 50]


def test_headline_counts_only_eligible_unmapped_support_before_zone_overlay():
    score = np.zeros((22, 28))
    score[1:8, 1:8] = .95
    score[16:20, 18:22] = .95
    sd = np.zeros_like(score)
    held = np.ones_like(score, dtype=bool)
    water = np.zeros_like(held)
    mapped = np.zeros_like(held)
    score[1, 1], sd[1, 2] = .90, .10
    held[1, 3] = False
    water[1, 4] = mapped[1, 5] = True
    support = headline.unmapped_groups(score, sd, held, water, mapped) != 0
    assert not support[1, 1:6].any()
    assert not support[16:20, 18:22].any()
    assert support.sum() == 44
    wildfire = np.zeros_like(held)
    wildfire[:, :5] = True
    built = np.full_like(score, 2_500)
    population = np.full_like(score, 20)
    stats = headline.zone_statistics(support, held & ~water, {'wildfire': wildfire, 'landslide': held},
                                     np.ones_like(held), built, population, 100, 50)
    assert stats['wildfire']['candidate_area_ha'] == .24
    assert stats['wildfire']['home_footprint_equivalents'] == 12
    assert stats['landslide']['candidate_area_ha'] == .44
    interval = audit.wilson(8, 15)
    assert interval == pytest.approx((.30117, .75190), abs=.00001)
    headline.adjust_for_audit(stats, {'positive_share': 8 / 15, 'wilson_95': interval}, 100, 50)
    assert stats['wildfire']['audit_adjusted_area_ha'] == pytest.approx(.24 * 8 / 15)
    assert stats['wildfire']['audit_adjusted_home_equivalents_95'] == [4, 9]


def test_advanced_artifacts_are_aligned_and_receipted():
    output = train.OUTPUT
    doc = base.read_json(output / 'receipts.json')
    metrics = base.read_json(output / 'metrics.json')
    assert {f['fold'] for f in metrics['fold_metrics']} == {1, 2, 3, 4}
    assert all(len(f['calibration_thresholds']) == len(CLASSES) for f in metrics['fold_metrics'])
    assert set(metrics['same_holdout_comparison']) == set(base.CLASSES)
    finds = base.read_json(output / 'finds.geojson')['features']
    report = base.read_json(output / 'headline.json')
    assert report['pixel_area_m2'] == 100
    assert report['receipts']['home footprint equivalents']['files']
    precision = report['visual_audit']
    with (output / 'audit.csv').open(newline='') as f:
        audit_rows = list(csv.DictReader(f))
    assert len({row['cluster_id'] for row in audit_rows}) == precision['clusters_audited']
    assert len(audit_rows) == min(audit.SAMPLE_SIZE, precision['clusters_in_frame'])
    assert all((output / row['chip']).is_file() and row['visual_reason'] for row in audit_rows)
    confirmed = sum(row['label'] == 'new_buildings' for row in audit_rows)
    assert precision['positive_share'] == confirmed / len(audit_rows)
    assert precision['wilson_95'] == pytest.approx(audit.wilson(confirmed, len(audit_rows)))
    with Image.open(output / 'audit_montage.png') as image:
        image.verify()
    for values in report['by_hazard'].values():
        assert 0 < report['intersection']['candidate_cells'] <= values['candidate_cells']
        assert values['candidate_cells'] <= values['screened_zone_cells'] <= values['mainland_zone_cells']
        assert values['candidate_area_ha'] == pytest.approx(values['candidate_cells'] * .01)
        assert values['screened_zone_fraction'] == values['screened_zone_cells'] / values['mainland_zone_cells']
        assert values['audit_adjusted_area_ha'] == pytest.approx(
            values['candidate_area_ha'] * precision['positive_share'])
        assert values['home_footprint_equivalents'] == round(
            values['candidate_area_ha'] * 10_000 * values['reference_built_share'] /
            report['median_exported_footprint_m2'])
    with Image.open(output / 'headline.png') as image:
        image.verify()
    assert 0 < len(finds) == doc['counts']['polygons'] <= publish.FIND_LIMIT
    assert set(doc['counts']['by_class']) <= set(publish.STYLES)
    assert all(doc['counts']['by_class'].get(name, 0) <= cap for name, cap in publish.CLASS_LIMITS.items())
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
        with rasterio.open(base.LAND) as land:
            water = base.warp_band(land, 'land_cover:water', valid, seg.transform, seg.crs) >= publish.WATER_SHARE
        city = shape(transform_geom('EPSG:4326', seg.crs,
                                    base.read_json(base.RAW / 'boundary_mainland.geojson')['geometry']))
        scores = dict(zip(seg.descriptions, seg.read()))
        scores.update(zip(change.descriptions, change.read()))
        gallery = (output.parent / 'JUDGES.md').read_text()
        assert '(results/headline.png)' in gallery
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
            assert p['score_mean'] >= .9
            assert 'uncertainty_std' not in p
            assert not water[pixels].any()
            kind = p['class_name']
            if kind == 'populated_built_area':
                yy, xx = np.nonzero(pixels)
                assert not publish.touches_block_margin((slice(yy.min(), yy.max() + 1),
                                                         slice(xx.min(), xx.max() + 1)))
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
