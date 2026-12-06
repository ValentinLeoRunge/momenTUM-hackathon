"""Apply the calibrated ensemble to both dates and package polygon finds with receipts."""
import argparse
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
import rasterio
from rasterio.features import shapes, rasterize
from rasterio.warp import transform_geom
from scipy.ndimage import find_objects, label, uniform_filter
from shapely.geometry import mapping, shape
from shapely.ops import unary_union
import torch

from model import satellite as base
from model.advanced import imagery
from model.advanced.network import CLASSES, SentinelUNet
from model.advanced.train import N_FOLDS, OUTPUT, configs, logits_map, probabilities

TRANSITIONS = ('new_built_surface', 'land_clearing')
STYLES = {'building': '#4AD5FF', 'populated_built_area': '#A9A4FF', 'urban_green_candidate': '#5CFC98',
          'new_built_surface': '#FFE050', 'land_clearing': '#FF91BB'}
LIMITS = {'building': (.40, 3, 128), 'populated_built_area': (.65, 12, 450),
          'urban_green_candidate': (.85, 8, 350), 'new_built_surface': (.22, 5, 250),
          'land_clearing': (.16, 5, 250)}
HAZARD_PRIORITIES = {'flood_river': 1., 'flood_coast': 1., 'wildfire': .95, 'liquefaction': .90,
                     'landslide': .90, 'quake_pga': .50, 'hot_days': .45}
MIN_ZONE_OVERLAP = .25
FIND_LIMIT = 20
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


def batches(cache, output, early, late, active, archive_active, change_valid):
    path = cache / 'ensemble.npz'
    dependencies = [base.digest(output / f'fold-{i}.pt') for i in range(1, N_FOLDS + 1)]
    dependencies.append(base.digest(Path(__file__)))
    dependencies.append(base.digest(Path(imagery.__file__)))
    dependencies.extend(base.digest(Path(__file__).with_name(name)) for name in ('network.py', 'train.py'))
    grid_key = '|'.join(dependencies)
    if path.exists():
        with np.load(path, allow_pickle=False) as result:
            if str(result['key']) == grid_key:
                print('Loaded ensemble raster cache', flush=True)
                return [result[k] for k in ('mean', 'sigma', 'delta', 'delta_sigma')]
    mean = np.zeros((len(CLASSES), *active.shape), np.float32)
    m2 = np.zeros_like(mean)
    delta = np.zeros((len(TRANSITIONS), *active.shape), np.float32)
    delta_m2 = np.zeros_like(delta)
    context = temporal_context(early, late)
    for i in range(1, N_FOLDS + 1):
        bundle = torch.load(output / f'fold-{i}.pt', weights_only=True, map_location='cpu')
        model = SentinelUNet().to(memory_format=torch.channels_last)
        model.load_state_dict(bundle['state'])
        after = probabilities(logits_map(model, late, active), bundle['calibration'])
        before = probabilities(logits_map(model, early, archive_active), bundle['calibration'])
        update_moments(mean, m2, after, i)
        update_moments(delta, delta_m2, temporal_scores(before, after, change_valid, context), i)
        print(f'Ensemble inference {i}/{N_FOLDS}: current + archive', flush=True)
    sigma = np.sqrt(np.maximum(m2 / N_FOLDS, 0))
    delta_sigma = np.sqrt(np.maximum(delta_m2 / N_FOLDS, 0))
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
            'urban_green_candidate': (green, sigma[2], urban_green),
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


def regions(candidates, zones):
    index = base.read_json(base.BASELINE / 'overlays/index.json')
    local = base.HAZARDS[:-2]
    local_zones = np.logical_or.reduce([zones[kind] >= base.ZONE_THRESHOLD for kind in local])
    choices = []
    for kind, (p, sd, use) in candidates.items():
        cutoff, minimum, maximum = LIMITS[kind]
        connected, n = label(use & (p >= cutoff) & local_zones)
        counts = np.bincount(connected.ravel())
        for ident, sl in enumerate(find_objects(connected, max_label=n), 1):
            if not minimum <= counts[ident] <= maximum:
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
    return picked


def chip(path, early, late, archive_valid, current_valid, zone, geometry, row, col, tx, color):
    h, w = zone.shape
    radius = 32
    y, x = max(0, min(h - 2*radius, row - radius)), max(0, min(w - 2*radius, col - radius))
    window = slice(y, y+2*radius), slice(x, x+2*radius)
    early_rgb, late_rgb = (v[:, window[0], window[1]].transpose(1, 2, 0).copy() for v in (early, late))
    early_rgb[~archive_valid[window]] = [24, 29, 46]
    late_rgb[~current_valid[window]] = [24, 29, 46]
    overlay = late_rgb.copy()
    keep = zone[window] >= base.ZONE_THRESHOLD
    overlay[keep] = (overlay[keep] * .68 + np.array([255, 128, 40]) * .32).astype(np.uint8)
    side = 256
    pair = Image.new('RGB', (3 * side + 8, side + 22), '#101827')
    local_tx = tx * rasterio.Affine.translation(x, y)
    footprint = rasterize([mapping(geometry)], (2*radius, 2*radius), transform=local_tx, dtype='uint8')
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
        row, col = (round(i) for i in site['center'])
        relpath = f'chips/{ident}.png'
        chip(output / relpath, early, late, archive_valid, clear, zones[primary], geometry, row, col, tx, STYLES[kind])
        ll = transform_geom(crs, 'EPSG:4326', mapping(geometry))
        center = transform_geom(crs, 'EPSG:4326', mapping(geometry.representative_point()))['coordinates']
        meaning = ('paired spectral/model evidence, not a probability' if kind in TRANSITIONS else
                   'calibrated vegetation-label probability, not park status' if kind == 'urban_green_candidate' else
                   'mean calibrated probability of the training proxy label')
        props = dict(class_name=kind, score_mean=site['confidence'], score_meaning=meaning,
                     uncertainty_std=site['uncertainty'], rank_score=site['score'], area_m2=geometry.area,
                     native_pixels=int(site['mask'].sum()), longitude=center[0], latitude=center[1],
                     primary_hazard=primary, primary_scenario=catalogue[primary]['worst_case'],
                     hazards=site['hazards'], chip=relpath)
        result.append(dict(type='Feature', id=ident, geometry=ll, properties=props))
        geometries.append((ident, geometry))
    if len(result) < 10:
        raise ValueError(f'Only {len(result)} independent hazard polygons; need at least ten')
    base.write_json(output / 'finds.geojson', dict(type='FeatureCollection', features=result))
    return result, geometries


def receipts(output, current, archive, clear, archive_valid, change_valid, found, affine, crs):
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
                 step='Apply each model to harmonized current Sentinel-2 reflectance, Platt-scale the logits, combine '
                      'mean probability and population standard deviation over four model members per native 10 m pixel.'),
        'change.tif': dict(files=['model/advanced/publish.py', 'model/advanced/imagery.py'],
                 step='Apply the same models to 2019 and 2026; evaluate per-member new-built or clearing score using '
                      'differences in built/vegetated/bare likelihood and NDVI/NDBI, stable water exclusion and SCL '
                      'quality flags. Aggregate paired scores across the four fold models; not a calibrated probability.'),
        'finds.geojson counts, native_pixels, area_m2, geometry and coordinates': dict(files=['segmentation.tif', 'change.tif',
                 'data/raw/boundary_mainland.geojson', 'data/raw/grid_100m.tif', 'data/raw/terrain_20m.tif'],
                 step='Threshold deployment rasters and local zones; form 4-connected components of eligible size, '
                      'vectorize native cells, clip rings to the mainland polygon, measure EPSG:32719 polygon m², convert '
                      'to WGS84 and count spatially separated class/hazard selections.'),
        'finds.geojson scores and uncertainties': dict(files=['segmentation.tif', 'change.tif',
                 'data/raw/grid_100m.tif', 'data/raw/terrain_20m.tif'], step='Average full-precision pixel scores and '
                      'ensemble standard deviations within each component. Rank by mean × primary-hazard zoned '
                      'fraction × its documented display weight; these weights do not compare hazard consequences.'),
        'finds.geojson per-feature hazards': dict(files=['data/raw/grid_100m.tif', 'data/raw/terrain_20m.tif',
                 'twin/public/data/baseline/overlays/index.json', 'twin/public/data/baseline/hazards.json'],
                 step='Nearest-neighbor warp each share band onto the 10 m grid, count finite and ≥0.5 cells, divide '
                      'zoned pixels by polygon raster support, average share in zoned pixels; attach per-hit file, band, '
                      'receipt, export cell size and catalogue scenario.'),
        'chips and interactive map': dict(files=['finds.geojson', 'data/raw/grid_100m.tif', 'data/raw/terrain_20m.tif'],
                 step='Render both Sentinel-2 dates on the same grid with a common display stretch. Tint zoned pixels '
                      'and outline the clipped prediction polygons; downsample map imagery to browser dimensions.')}
    base.write_json(output / 'receipts.json', dict(sources=previous,
        imagery={'current': current, 'archive': archive}, pretrained={'url': imagery.SSL_URL, 'sha256': imagery.SSL_SHA},
        labels={'building': 'base receipt: >=18.75% footprint vs zero coverage',
                'populated_built_area': 'base receipt: population and built_surface joint thresholds',
                'vegetated_land': 'base receipt: share >=0.8 vs share <=0.05',
                'water': 'mainland_land_100m.tif land_cover:water >=0.8 vs <=0.02',
                'bare_ground': 'mainland_land_100m.tif land_cover:bare >=0.5 vs <=0.02'},
        counts=dict(current_clear_pixels=int(clear.sum()), archive_clear_pixels=int(archive_valid.sum()),
                    paired_clear_pixels=int(change_valid.sum()), polygons=len(found),
                    by_class=dict(Counter(f['properties']['class_name'] for f in found)),
                    by_primary_hazard=dict(Counter(f['properties']['primary_hazard'] for f in found))),
        grid=dict(crop=list(clear.shape), crs=str(crs), affine=list(affine), storage_scale=SCALE, nodata=NODATA),
        rules=dict(active_scl=imagery.CLEAR, temporal_scl=imagery.CHANGE_CLEAR, limits=LIMITS,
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
    mean, sigma, delta, delta_sigma = batches(cache, output, early, late, clear, archive_valid, temporal)
    del early, late
    write_raster(output / 'segmentation.tif', [*mean, *sigma], (*CLASSES, *(f'{k}_ensemble_sd' for k in CLASSES)),
                 clear, tx, crs, 'calibrated pixel-label score and ensemble standard deviation')
    write_raster(output / 'change.tif', [*delta, *delta_sigma], (*TRANSITIONS, *(f'{k}_ensemble_sd' for k in TRANSITIONS)),
                 temporal, tx, crs, 'uncalibrated temporal evidence score and ensemble standard deviation')
    cand = candidate_maps(mean, sigma, delta, delta_sigma, clear, temporal)
    zones = base.hazard_bands(valid, tx, crs)
    selected = shortlist(regions(cand, zones))
    points, projected = export_polygons(output, selected, tx, crs, earlier_rgb, latest_rgb, archive_valid, clear, zones)
    receipts(output, now, old, clear, archive_valid, temporal, points, tx, crs)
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
