"""Publish held-out polygon finds and paired temporal evidence."""
import argparse
from collections import Counter
from hashlib import sha256
from inspect import getsource
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
import rasterio
from rasterio.features import shapes, rasterize
from rasterio.warp import transform_geom
from scipy.ndimage import binary_dilation, find_objects, label, uniform_filter
from shapely.geometry import mapping, shape
from shapely.ops import unary_union
import torch

from model import satellite as base
from model.advanced import imagery
from model.advanced.network import CLASSES, SentinelUNet
from model.advanced.train import N_FOLDS, OUTPUT, SEED, block_grid, block_logits, configs, masks, probabilities

TRANSITIONS = ('new_built_surface', 'land_clearing')
OPEN_SPACE = 'vegetated_open_space_in_built_up_areas'
STYLES = {'building': '#4AD5FF', 'populated_built_area': '#A9A4FF', OPEN_SPACE: '#5CFC98',
          'new_built_surface': '#FFE050', 'land_clearing': '#FF91BB'}
FIND_MIN_SCORE = .9
FIND_MAX_SD = .1
FIND_MIN_PIXELS = 30
CHANGE_JOIN_RADIUS = 2
DROPOUT_DRAWS = 8
HAZARD_PRIORITIES = {'flood_river': 1., 'flood_coast': 1., 'wildfire': .95, 'liquefaction': .90,
                     'landslide': .90, 'quake_pga': .50, 'hot_days': .45}
MIN_ZONE_OVERLAP = .25
FIND_LIMIT = 15
NODATA = 65535
SCALE = 10_000


def indices(cube):
    red, nir, swir = (cube[i] for i in (2, 6, 8))
    return (nir - red) / (nir + red + .02), (swir - nir) / (swir + nir + .02)


def temporal_context(old_cube, new_cube):
    old_ndvi, old_ndbi = indices(old_cube)
    new_ndvi, new_ndbi = indices(new_cube)
    return old_ndvi - new_ndvi, new_ndbi - old_ndbi


def temporal_scores(early, late, change_valid, context):
    old_building, old_populated, old_veg, old_water, old_bare = early
    new_building, new_populated, _, new_water, new_bare = late
    lower_ndvi, higher_ndbi = context
    old_built = np.maximum(old_building, old_populated)
    new_built = np.maximum(new_building, new_populated)
    gain = np.clip((new_built - old_built - .15) / .35, 0, 1)
    old_unbuilt = np.maximum(old_veg, old_bare)
    corroborated = (lower_ndvi >= .12) | (higher_ndbi >= .10)
    water_free = (old_water < .25) & (new_water < .25)
    developed = np.where(change_valid & water_free & corroborated, old_unbuilt * new_built * gain, 0)
    enclosed = uniform_filter((new_built > .5).astype(np.float32), size=31)
    clearance = (lower_ndvi >= .20) & (higher_ndbi >= .04) & (enclosed >= .12)
    clearing = np.where(change_valid & water_free & clearance, old_veg * new_bare * (1 - old_bare), 0)
    return np.stack((developed, clearing))


def update_moments(mean, m2, sample, n):
    delta = sample - mean
    mean += delta / n
    m2 += delta * (sample - mean)


def batches(cache, output, early, late, active, change_valid, scenes):
    path = cache / 'heldout.npz'
    dependencies = [base.digest(output / f'fold-{i}.pt') for i in range(1, N_FOLDS + 1)]
    dependencies.extend(base.digest(Path(__file__).with_name(name)) for name in ('network.py', 'train.py'))
    dependencies.append(base.digest(Path(imagery.__file__)))
    dependencies.append(base.digest(Path(base.__file__)))
    dependencies.extend(asset['window_sha256'] for scene in scenes for asset in scene['assets'].values())
    dependencies.append(sha256(''.join(getsource(f) for f in
                        (batches, indices, temporal_context, temporal_scores, update_moments)).encode()).hexdigest())
    dependencies.append(str(DROPOUT_DRAWS))
    grid_key = '|'.join(dependencies)
    if path.exists():
        with np.load(path, allow_pickle=False) as result:
            if str(result['key']) == grid_key:
                print('Loaded held-out raster cache', flush=True)
                return [result[k] for k in ('mean', 'sigma', 'delta', 'delta_sigma')]
    mean = np.zeros((len(CLASSES), *active.shape), np.float32)
    sigma = np.zeros_like(mean)
    delta = np.zeros((len(TRANSITIONS), *active.shape), np.float32)
    delta_sigma = np.zeros_like(delta)
    context = temporal_context(early, late)
    for i in range(1, N_FOLDS + 1):
        bundle = torch.load(output / f'fold-{i}.pt', weights_only=True, map_location='cpu')
        model = SentinelUNet().to(memory_format=torch.channels_last)
        model.load_state_dict(bundle['state'])
        _, _, held = masks(active.shape, active, i - 1)
        paired = held & change_valid
        fold_mean = np.zeros((len(CLASSES), int(held.sum())), np.float32)
        fold_delta = np.zeros((len(TRANSITIONS), int(paired.sum())), np.float32)
        m2, delta_m2 = np.zeros_like(fold_mean), np.zeros_like(fold_delta)
        for draw in range(DROPOUT_DRAWS):
            seed = SEED + i * DROPOUT_DRAWS + draw
            torch.manual_seed(seed)
            after = probabilities(block_logits(model, late, held, dropout=True), bundle['calibration'])
            torch.manual_seed(seed)
            before = probabilities(block_logits(model, early, held, dropout=True), bundle['calibration'])
            update_moments(fold_mean, m2, after[:, held], draw + 1)
            update_moments(fold_delta, delta_m2, temporal_scores(before, after, paired, context)[:, paired], draw + 1)
        mean[:, held] = fold_mean
        sigma[:, held] = np.sqrt(np.maximum(m2 / DROPOUT_DRAWS, 0))
        delta[:, paired] = fold_delta
        delta_sigma[:, paired] = np.sqrt(np.maximum(delta_m2 / DROPOUT_DRAWS, 0))
        print(f'Held-out inference {i}/{N_FOLDS}: {DROPOUT_DRAWS} paired dropout draws', flush=True)
    np.savez(path, key=grid_key, mean=mean, sigma=sigma, delta=delta, delta_sigma=delta_sigma)
    return mean, sigma, delta, delta_sigma


def write_raster(path, arrays, names, keep, affine, crs, units):
    with rasterio.open(path, 'w', driver='GTiff', width=keep.shape[1], height=keep.shape[0],
                       crs=crs, transform=affine, count=len(arrays), nodata=NODATA,
                       dtype='uint16', tiled=True, compress='deflate', predictor=2) as dst:
        for i, (array, name) in enumerate(zip(arrays, names), 1):
            band = np.rint(np.clip(array, 0, 1) * SCALE).astype(np.uint16)
            band[~keep] = NODATA
            dst.write(band, i)
            dst.set_band_description(i, name)
        dst.scales = (1 / SCALE,) * len(arrays)
        dst.update_tags(units=units, sentinel2_current=base.SCENE, sentinel2_archive=imagery.ARCHIVE)


def candidate_maps(mean, sigma, change, change_sigma, clear, temporal):
    building, populated, green, _, _ = mean
    built = np.maximum(building, populated)
    density = uniform_filter((built >= .50).astype(np.float32), size=23)
    # A green component must lie inside built-up context, not merely next to a rural hillside.
    urban_green = clear & (density >= .18) & (density <= .85) & (populated < .55)
    return {'building': (building, sigma[0], clear), 'populated_built_area': (populated, sigma[1], clear),
            OPEN_SPACE: (green, sigma[2], urban_green),
            'new_built_surface': (change[0], change_sigma[0], temporal),
            'land_clearing': (change[1], change_sigma[1], temporal)}


def hazard_details(pixel_mask, window, zones, index):
    result = []
    for kind, band in zones.items():
        values = band[window][pixel_mask]
        has_data = np.isfinite(values)
        count = int(has_data.sum())
        zoned = has_data & (values >= base.ZONE_THRESHOLD)
        zone_pixels = int(zoned.sum())
        if not zone_pixels:
            continue
        ratio = zone_pixels / len(values)
        result.append(dict(layer=kind, zone_pixels=zone_pixels, data_pixels=count,
                           zone_fraction=ratio, mean_share_in_zone=float(np.mean(values[zoned])),
                           ranking_weight=HAZARD_PRIORITIES[kind], priority=ratio * HAZARD_PRIORITIES[kind],
                           source_file=base.hazard_file(kind), source_band=base.hazard_band_name(kind),
                           source_call_id=index[kind]['call_id'], export_cell_m=index[kind]['cell_m']))
    return sorted(result, key=lambda h: (-h['priority'], h['layer']))


def connected_support(eligible, join_radius):
    if not join_radius:
        return label(eligible)
    structure = np.ones((3, 3), bool)
    expanded = binary_dilation(eligible, structure=structure, iterations=join_radius)
    connected, n = label(expanded, structure=structure)
    connected[~eligible] = 0
    return connected, n


def regions(candidates, zones):
    index = base.read_json(base.BASELINE / 'overlays/index.json')
    local = base.HAZARDS[:-2]
    choices = []
    for kind, (p, sd, use) in candidates.items():
        eligible = use & (p >= FIND_MIN_SCORE) & (sd < FIND_MAX_SD)
        connected, n = connected_support(eligible, CHANGE_JOIN_RADIUS if kind in TRANSITIONS else 0)
        counts = np.bincount(connected.ravel())
        for ident, sl in enumerate(find_objects(connected, max_label=n), 1):
            if counts[ident] < FIND_MIN_PIXELS:
                continue
            mask = connected[sl] == ident
            hazards = hazard_details(mask, sl, zones, index)
            primary = next((h for h in hazards if h['layer'] in local and h['zone_fraction'] >= MIN_ZONE_OVERLAP), None)
            if primary is None:
                continue
            avg, std = float(p[sl][mask].mean()), float(sd[sl][mask].mean())
            center = np.argwhere(mask).mean(axis=0) + [sl[0].start, sl[1].start]
            score = avg * primary['priority']
            choices.append(dict(kind=kind, score=score, confidence=avg, uncertainty=std, sl=sl, mask=mask,
                                center=center, primary=primary['layer'], hazards=hazards))
    return sorted(choices, key=lambda site: (-site['score'], site['uncertainty'], site['kind']))


def shortlist(choices):
    picked, identities = [], set()

    def take(candidate):
        key = id(candidate)
        if key in identities or any(np.linalg.norm(candidate['center'] - p['center']) < 18 for p in picked):
            return False
        picked.append(candidate)
        identities.add(key)
        return True

    for kind in STYLES:
        available = [c for c in choices if c['kind'] == kind]
        added, used = 0, set()
        for item in available:
            if item['primary'] not in used and take(item):
                used.add(item['primary'])
                added += 1
                if added == 2:
                    break
        for item in available:
            if added >= 2:
                break
            added += take(item)
    for hazard in base.HAZARDS[:-2]:
        if not any(p['primary'] == hazard for p in picked):
            for item in choices:
                if item['primary'] == hazard and take(item):
                    break
    for item in choices:
        if len(picked) >= FIND_LIMIT:
            break
        take(item)
    return sorted(picked[:FIND_LIMIT], key=lambda site: -site['score'])


def chip(path, early, late, archive_valid, current_valid, zone, geometry, tx, color):
    h, w = zone.shape
    min_x, min_y, max_x, max_y = geometry.bounds
    x0, y0 = (~tx) * (min_x, max_y)
    x1, y1 = (~tx) * (max_x, min_y)
    span = max(64, int(np.ceil(max(x1 - x0, y1 - y0))) + 20)
    width, height = min(span, w), min(span, h)
    x = max(0, min(w - width, round((x0 + x1 - width) / 2)))
    y = max(0, min(h - height, round((y0 + y1 - height) / 2)))
    window = slice(y, y+height), slice(x, x+width)
    early_rgb, late_rgb = (v[:, window[0], window[1]].transpose(1, 2, 0).copy() for v in (early, late))
    early_rgb[~archive_valid[window]] = [24, 29, 46]
    late_rgb[~current_valid[window]] = [24, 29, 46]
    overlay = late_rgb.copy()
    keep = zone[window] >= base.ZONE_THRESHOLD
    overlay[keep] = (overlay[keep] * .68 + np.array([255, 128, 40]) * .32).astype(np.uint8)
    side = 256
    pair = Image.new('RGB', (3 * side + 8, side + 22), '#101827')
    local_tx = tx * rasterio.Affine.translation(x, y)
    footprint = rasterize([mapping(geometry)], (height, width), transform=local_tx, dtype='uint8')
    for i, (panel, title) in enumerate(zip((early_rgb, late_rgb, overlay), ('Apr 2019', 'May 2026', 'May 2026 + hazard / find'))):
        offset = i * (side + 4)
        image = Image.fromarray(panel).resize((side, side), Image.Resampling.NEAREST)
        if i == 2:
            border = footprint.astype(bool) & (uniform_filter(footprint.astype(np.float32), size=3) < .999)
            mask = Image.fromarray(border).resize((side, side), Image.Resampling.NEAREST)
            image.paste(color, (0, 0, side, side), mask)
        pair.paste(image, (offset, 22))
        ImageDraw.Draw(pair).text((offset + 5, 4), title, fill='#e5eeff')
    pair.save(path, optimize=True)


def export_polygons(output, sites, tx, crs, early, late, archive_valid, clear, zones):
    valid_boundary = base.read_json(base.RAW / 'boundary_mainland.geojson')['geometry']
    mainland = shape(transform_geom('EPSG:4326', crs, valid_boundary))
    catalogue = {h['name']: h for h in base.read_json(base.BASELINE / 'hazards.json')}
    result, geometries = [], []
    chip_directory = output / 'chips'
    chip_directory.mkdir(exist_ok=True)
    for site in sites:
        y, x = (r.start for r in site['sl'])
        transform = tx * rasterio.Affine.translation(x, y)
        polygons = [shape(g) for g, value in shapes(site['mask'].astype('uint8'), mask=site['mask'], transform=transform) if value]
        geometry = unary_union(polygons).intersection(mainland)
        if geometry.is_empty or geometry.geom_type not in ('Polygon', 'MultiPolygon'):
            continue
        ident = f'region-{len(result) + 1:02d}'
        kind, primary = site['kind'], site['primary']
        relpath = f'chips/{ident}.png'
        chip(output / relpath, early, late, archive_valid, clear, zones[primary], geometry, tx, STYLES[kind])
        ll = transform_geom(crs, 'EPSG:4326', mapping(geometry))
        center = transform_geom(crs, 'EPSG:4326', mapping(geometry.representative_point()))['coordinates']
        meaning = ('paired spectral/model evidence, not a probability' if kind in TRANSITIONS else
                   'calibrated vegetation-label probability, not park status' if kind == OPEN_SPACE else
                   'mean calibrated probability of the training proxy label')
        hazard = catalogue[primary]
        scenario = hazard['in_zone_rule'] if hazard['worst_case'] == 'the map' else hazard['worst_case']
        props = dict(class_name=kind, score_mean=site['confidence'], score_meaning=meaning,
                     uncertainty_std=site['uncertainty'], rank_score=site['score'], area_m2=geometry.area,
                     native_pixels=int(site['mask'].sum()), held_out=True, longitude=center[0], latitude=center[1],
                     primary_hazard=primary, primary_scenario=scenario,
                     hazards=site['hazards'], chip=relpath)
        result.append(dict(type='Feature', id=ident, geometry=ll, properties=props))
        geometries.append((ident, geometry))
    chips = {f['properties']['chip'] for f in result}
    for path in chip_directory.glob('region-*.png'):
        if f'chips/{path.name}' not in chips:
            path.unlink()
    base.write_json(output / 'finds.geojson', dict(type='FeatureCollection', features=result))
    return result, geometries


def receipts(output, current, archive, mainland, clear, archive_valid, change_valid, found, zones, affine, crs):
    previous = base.read_json(base.HERE / 'results/receipts.json')['sources']
    scopes = {
        'imagery, grid and counts': dict(files=['model/advanced/imagery.py', 'model/advanced/publish.py',
                 'data/raw/s2_scene.tif', 'data/raw/boundary_mainland.geojson', 'finds.geojson'],
                 step='Align public Sentinel-2 COGs to the original RGB mainland crop. Record each STAC asset, its '
                      'declared and applied scaling and cropped DN checksum; skip an already-applied BOA offset. '
                      'Count mainland pixels with nonzero source samples and the retained SCL codes per scene and '
                      'in the paired mask; tally exported features by category and primary hazard.'),
        'metrics.json model and training configuration, rules and grid storage': dict(
                 files=['model/advanced/network.py', 'model/advanced/train.py', 'model/advanced/publish.py',
                        'model/advanced/imagery.py', 'model/satellite.py'],
                 step='Record the actual CPU training run parameters, blocked split settings, SCL classes, '
                      'candidate limits, zone share cutoffs, ranking weights and GeoTIFF scale/nodata constants.'),
        'metrics.json#/fold_metrics/* and #/pooled_oof/*': dict(files=['model/advanced/train.py',
                 'data/raw/buildings.geojson', 'data/raw/grid_100m.tif', 'data/derived/mainland_land_100m.tif'],
                 step='Hold back a complete 960 m tile fold; calibrate sigmoid outputs with logistic regression on '
                      'different 960 m blocks. Keep both training and scoring patches inside their own blocks; exclude '
                      'an 110 m border from label loss and scoring. Compare only unambiguous thresholded weak labels. '
                      'Compute AP, Brier, 10-bin ECE, fixed 0.5 and operating-point metrics. An operating threshold '
                      'maximizes F1 on non-test calibration blocks for its fold and class. Pool exactly one '
                      'out-of-fold prediction per eligible pixel.'),
        'metrics.json#/same_holdout_comparison': dict(files=['model/results/predictions.tif',
                 'model/advanced/train.py', 'data/raw/buildings.geojson', 'data/raw/grid_100m.tif',
                 'data/derived/mainland_land_100m.tif'], step='Evaluate v1 raster divided by 100 and v2 fold 1 on the '
                      'same clear held-out pixels with the same class labels and metric functions.'),
        'metrics.json#/parameters and #/fold_metrics/*/loss': dict(files=['model/advanced/network.py',
                 'model/advanced/train.py', 'data/raw/buildings.geojson', 'data/raw/grid_100m.tif',
                 'data/derived/mainland_land_100m.tif'], step='Count trainable tensors; record per-epoch mean weighted '
                      'masked BCE + soft Dice training loss; list Platt coefficients and sample counts per fold.'),
        'segmentation.tif': dict(files=[f'model/advanced/results/fold-{i}.pt' for i in range(1, N_FOLDS+1)],
                 step='Use only the checkpoint that excluded the pixel’s entire spatial block from fitting and '
                      'calibration; Platt-scale repeated dropout logits and compute the mean and population standard '
                      'deviation across those draws. Mask block margins and invalid imagery.'),
        'change.tif': dict(files=['model/advanced/publish.py', 'model/advanced/imagery.py'],
                 step='Apply the same models to 2019 and 2026; evaluate per-member new-built or clearing score using '
                      'differences in built/vegetated/bare likelihood and NDVI/NDBI, stable water exclusion and SCL '
                      'quality flags. Reuse each dropout seed for the two dates; aggregate paired draws of the '
                      'pixel’s held-out checkpoint only. Change evidence is not a calibrated probability.'),
        'finds.geojson counts, native_pixels, area_m2, geometry and coordinates': dict(files=['segmentation.tif', 'change.tif',
                 'data/raw/boundary_mainland.geojson', 'data/raw/grid_100m.tif', 'data/raw/terrain_20m.tif'],
                 step='Apply the score and disagreement gates to every held-out native cell. Form connected '
                      'components; temporarily dilate change support for grouping, then remove all dilated-only cells. '
                      'Require size and primary-hazard overlap, vectorize native cells, clip to mainland, measure area '
                      'in EPSG:32719, and convert to WGS84.'),
        'finds.geojson scores and uncertainties': dict(files=['segmentation.tif', 'change.tif',
                 'data/raw/grid_100m.tif', 'data/raw/terrain_20m.tif'], step='Average full-precision pixel scores and '
                      'dropout standard deviations within each component. Rank by mean × primary-hazard zoned '
                      'fraction × its documented display weight; these weights do not compare hazard consequences.'),
        'finds.geojson per-feature hazards': dict(files=['data/raw/grid_100m.tif', 'data/raw/terrain_20m.tif',
                 'twin/public/data/baseline/overlays/index.json', 'twin/public/data/baseline/hazards.json'],
                 step='Nearest-neighbor warp each share band onto the 10 m grid, count finite and ≥0.5 cells, divide '
                      'zoned pixels by polygon raster support, average share in zoned pixels; attach per-hit file, band, '
                      'receipt, export cell size and catalogue scenario.'),
        'mainland zone coverage': dict(files=['data/raw/grid_100m.tif', 'data/raw/terrain_20m.tif',
                 'data/raw/boundary_mainland.geojson', 'data/raw/s2_scene.tif'],
                 step='Count every mainland grid cell with hazard share at or above the zone cutoff and divide by '
                      'the entire mainland reference grid, including any cells with missing hazard data.'),
        'chips and interactive map': dict(files=['finds.geojson', 'data/raw/grid_100m.tif', 'data/raw/terrain_20m.tif'],
                 step='Render both Sentinel-2 dates on the same grid with a common display stretch. Tint zoned pixels '
                      'and outline the clipped prediction polygons; downsample map imagery to browser dimensions.')}
    mainland_cells = int(mainland.sum())
    coverage = {kind: int(np.count_nonzero(mainland & (band >= base.ZONE_THRESHOLD))) for kind, band in zones.items()}
    base.write_json(output / 'receipts.json', dict(sources=previous,
        imagery={'current': current, 'archive': archive}, pretrained={'url': imagery.SSL_URL, 'sha256': imagery.SSL_SHA},
        labels={'building': 'base receipt: >=18.75% footprint vs zero coverage',
                'populated_built_area': 'base receipt: population and built_surface joint thresholds',
                'vegetated_land': 'base receipt: share >=0.8 vs share <=0.05',
                'water': 'mainland_land_100m.tif land_cover:water >=0.8 vs <=0.02',
                'bare_ground': 'mainland_land_100m.tif land_cover:bare >=0.5 vs <=0.02'},
        counts=dict(current_clear_pixels=int(clear.sum()), archive_clear_pixels=int(archive_valid.sum()),
                    paired_clear_pixels=int(change_valid.sum()), polygons=len(found), mainland_cells=mainland_cells,
                    mainland_zone_cells=coverage, mainland_zone_fraction={k: v / mainland_cells for k, v in coverage.items()},
                    by_class=dict(Counter(f['properties']['class_name'] for f in found)),
                    by_primary_hazard=dict(Counter(f['properties']['primary_hazard'] for f in found))),
        grid=dict(crop=list(clear.shape), crs=str(crs), affine=list(affine), storage_scale=SCALE, nodata=NODATA),
        rules=dict(active_scl=imagery.CLEAR, temporal_scl=imagery.CHANGE_CLEAR,
                   min_score=FIND_MIN_SCORE, max_sd_exclusive=FIND_MAX_SD, min_pixels=FIND_MIN_PIXELS,
                   max_finds=FIND_LIMIT, change_join_radius_pixels=CHANGE_JOIN_RADIUS, dropout_draws=DROPOUT_DRAWS,
                   zone_pixel_cutoff=base.ZONE_THRESHOLD, minimum_zone_fraction=MIN_ZONE_OVERLAP,
                   per_hazard_weight=HAZARD_PRIORITIES), numbers=scopes))


def run(cache, output, threads):
    configs(cache, output, threads)
    valid, tx, crs = imagery.grid()
    late, late_scl, late_usable, latest_rgb, now = imagery.scene(cache, base.SCENE, valid.shape, tx, crs)
    early, early_scl, early_usable, earlier_rgb, old = imagery.scene(cache, imagery.ARCHIVE, valid.shape, tx, crs)
    clear = valid & late_usable & np.isin(late_scl, imagery.CLEAR)
    archive_valid = valid & early_usable & np.isin(early_scl, imagery.CLEAR)
    temporal = clear & archive_valid & np.isin(early_scl, imagery.CHANGE_CLEAR) & np.isin(late_scl, imagery.CHANGE_CLEAR)
    mean, sigma, delta, delta_sigma = batches(cache, output, early, late, clear, temporal, (now, old))
    del early, late
    _, core, _ = block_grid(valid.shape)
    held, held_temporal = clear & core, temporal & core
    write_raster(output / 'segmentation.tif', [*mean, *sigma], (*CLASSES, *(f'{k}_dropout_sd' for k in CLASSES)),
                 held, tx, crs, 'held-out calibrated pixel-label score and dropout standard deviation')
    write_raster(output / 'change.tif', [*delta, *delta_sigma], (*TRANSITIONS, *(f'{k}_dropout_sd' for k in TRANSITIONS)),
                 held_temporal, tx, crs, 'held-out temporal evidence score and dropout standard deviation')
    cand = candidate_maps(mean, sigma, delta, delta_sigma, held, held_temporal)
    zones = base.hazard_bands(valid, tx, crs)
    selected = shortlist(regions(cand, zones))
    points, projected = export_polygons(output, selected, tx, crs, earlier_rgb, latest_rgb, archive_valid, clear, zones)
    receipts(output, now, old, valid, clear, archive_valid, temporal, points, zones, tx, crs)
    from model.advanced.judge import render
    render(output, points, projected, earlier_rgb, latest_rgb, zones, tx, valid)
    counts = Counter(f['properties']['class_name'] for f in points)
    print(f'Published {len(points)} hazard polygons across {len(counts)} categories: {dict(counts)}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=imagery.CACHE)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--threads', type=int, default=3)
    args = parser.parse_args()
    run(args.cache, args.output, args.threads)
