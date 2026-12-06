"""Fine-tune an imagery-only detector, then intersect predictions with PangeAI zones."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
from PIL import Image, ImageDraw
import rasterio
from affine import Affine
from rasterio.features import geometry_mask, rasterize
from rasterio.warp import reproject, Resampling, transform_geom
from rasterio.windows import Window, from_bounds
import requests
from scipy.ndimage import uniform_filter
import sklearn
from sklearn.metrics import average_precision_score, classification_report
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RAW = ROOT / 'data/raw'
BASELINE = ROOT / 'twin/public/data/baseline'
LAND = ROOT / 'data/derived/mainland_land_100m.tif'
SCENE = 'S2C_19HBD_20260502_0_L2A'
SCENE_DATE = '2026-05-02T14:52:08.654000Z'
VISUAL = ('https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/'
          f'19/H/BD/2026/5/{SCENE}/TCI.tif')
ZONE_THRESHOLD = .5
CLASSES = ('building', 'populated_built_area', 'vegetated_land')
FIND_LIMITS = {'building': 10, 'populated_built_area': 2, 'vegetated_land': 1}
FIND_THRESHOLDS = {'building': .995, 'populated_built_area': .98, 'vegetated_land': .98}
VEGETATION = ('tree cover', 'shrubland', 'grassland', 'wetland', 'mangroves', 'moss and lichen')
HAZARDS = ('flood_river', 'flood_coast', 'wildfire', 'liquefaction', 'landslide',
           'quake_pga', 'hot_days')
SEED = 42
BLOCK = 96  # 960 m in the Sentinel grid
BUFFER = 11  # pixels removed on both sides of block boundaries for evaluation
RADIUS = 16  # chip radius in native pixels


def read_json(path):
    return json.loads(path.read_text())


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def scene_file(path):
    expected = next(row['sha256'] for row in read_json(RAW / 'manifest.json')
                    if row['path'] == 'data/raw/s2_scene.tif')
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix('.part')
        try:
            with requests.get(VISUAL, stream=True, timeout=(20, 120)) as response:
                response.raise_for_status()
                with part.open('wb') as stream:
                    for chunk in response.iter_content(1024 * 1024):
                        stream.write(chunk)
            if digest(part) != expected:
                raise ValueError('Downloaded Sentinel-2 scene does not match the PangeAI receipt')
            part.replace(path)
        finally:
            part.unlink(missing_ok=True)
    elif digest(path) != expected:
        raise ValueError(f'{path} does not match the PangeAI Sentinel-2 receipt')
    return path


def scene_crop(path):
    geometry = read_json(RAW / 'boundary_mainland.geojson')['geometry']
    with rasterio.open(path) as src:
        geom = transform_geom('EPSG:4326', src.crs, geometry)
        bounds = rasterio.features.bounds(geom)
        raw = from_bounds(*bounds, transform=src.transform)
        col, row = np.floor([raw.col_off, raw.row_off]).astype(int) - RADIUS
        stop_col, stop_row = np.ceil([raw.col_off + raw.width, raw.row_off + raw.height]).astype(int) + RADIUS
        window = Window(col, row, stop_col - col, stop_row - row)
        rgb = src.read([1, 2, 3], window=window, boundless=True, fill_value=0)
        affine = src.window_transform(window)
        crs = src.crs
    city = geometry_mask([geom], rgb.shape[1:], affine, invert=True)
    return rgb, city & (rgb != 0).any(axis=0), affine, crs


def image_features(rgb):
    rgb = rgb.astype(np.float32) / 255
    bands = list(rgb)
    for band in rgb:
        for width in (3, 7, 15):
            mean = uniform_filter(band, size=width)
            dev = np.sqrt(np.maximum(uniform_filter(band ** 2, size=width) - mean ** 2, 0))
            bands.extend([mean, dev])
    intensity = rgb.sum(axis=0) + .01
    bands.extend([(rgb[1] - rgb[0]) / intensity, (rgb[0] - rgb[2]) / intensity])
    return np.stack(bands, axis=-1)


def split_masks(shape, valid):
    y, x = np.ogrid[:shape[0], :shape[1]]
    spatial_holdout = (3 * (x // BLOCK) + y // BLOCK) % 4 == 0
    core = ((x % BLOCK >= BUFFER) & (x % BLOCK < BLOCK - BUFFER) &
            (y % BLOCK >= BUFFER) & (y % BLOCK < BLOCK - BUFFER))
    return valid & core & ~spatial_holdout, valid & core & spatial_holdout


def warp_band(src, name, valid, affine, crs):
    dst = np.full(valid.shape, np.nan, dtype=np.float32)
    index = src.descriptions.index(name) + 1
    reproject(rasterio.band(src, index), dst, dst_transform=affine, dst_crs=crs,
              dst_nodata=np.nan, resampling=Resampling.nearest)
    return dst


def coverage(features, valid, affine, crs, oversampling=4):
    geometries = [transform_geom('EPSG:4326', crs, f['geometry']) for f in features]
    h, w = valid.shape
    if not geometries:
        return np.zeros(valid.shape, dtype=np.float32)
    mask = rasterize(geometries, out_shape=(h * oversampling, w * oversampling), dtype='uint8',
                     transform=affine * Affine.scale(1 / oversampling))
    return mask.reshape(h, oversampling, w, oversampling).mean(axis=(1, 3), dtype=np.float32)


def labels(valid, affine, crs):
    with rasterio.open(RAW / 'grid_100m.tif') as src:
        population = warp_band(src, 'population', valid, affine, crs)
        built = warp_band(src, 'built_surface', valid, affine, crs)
    footprints = coverage(read_json(RAW / 'buildings.geojson')['features'], valid, affine, crs)
    with rasterio.open(LAND) as src:
        vegetation = sum(warp_band(src, f'land_cover:{name}', valid, affine, crs) for name in VEGETATION)
    weak = (built >= 1500, built <= 50)
    targets = {
        'building': (footprints >= .1875, footprints == 0),
        'populated_built_area': ((population >= 15) & (built >= 800), (population <= 1) & (built <= 400)),
        'vegetated_land': (vegetation >= .8, vegetation <= .05),
    }
    return weak, targets


def fit_epochs(model, x, positive, negative, epochs, rng):
    pools = [np.flatnonzero(mask) for mask in (negative, positive)]
    if min(map(len, pools)) < 20:
        raise ValueError(f'Not enough labelled training pixels: {list(map(len, pools))}')
    # Limit class imbalance without repeating tiny positive pools excessively.
    n = min(24_000, 3 * min(map(len, pools)))
    sizes = [min(n, len(pool)) for pool in pools]
    target = np.repeat([0, 1], sizes)
    weights = np.repeat([n / size for size in sizes], sizes)
    for _ in range(epochs):
        ids = np.concatenate([rng.choice(pool, size, replace=False) for pool, size in zip(pools, sizes)])
        order = rng.permutation(len(ids))
        model.partial_fit(x[ids[order]], target[order], classes=[0, 1], sample_weight=weights[order])
    return model


def fit(features, train, test, weak, targets):
    rng = np.random.default_rng(SEED)
    x = features[train]
    scaler = StandardScaler().fit(x)
    x = scaler.transform(x)
    coarse = MLPClassifier(hidden_layer_sizes=(32, 16), learning_rate_init=.002, random_state=SEED)
    fit_epochs(coarse, x, *(mask[train] for mask in weak), 10, rng)
    x_test = scaler.transform(features[test])
    coarse_scores = coarse.predict_proba(x_test)[:, 1]
    metrics, heads = {}, {}
    for kind, (positive, negative) in targets.items():
        head = fit_epochs(copy.deepcopy(coarse), x, positive[train], negative[train], 20, rng)
        heads[kind] = head
        use = (positive | negative)[test]
        y = positive[test][use].astype(int)
        scores = head.predict_proba(x_test[use])[:, 1]
        metrics[kind] = dict(training_positive=int(positive[train].sum()),
                             training_negative=int(negative[train].sum()),
                             average_precision=float(average_precision_score(y, scores)) if y.any() else None,
                             pretrained_average_precision=float(average_precision_score(y, coarse_scores[use])) if y.any() else None,
                             report=classification_report(y, scores >= .5, labels=[0, 1],
                                                          target_names=['negative', 'positive'],
                                                          output_dict=True, zero_division=0))
    return dict(scaler=scaler, heads=heads), metrics


def predict(features, valid, bundle):
    indices = np.flatnonzero(valid)
    flat = features.reshape(-1, features.shape[-1])
    scores = {kind: np.full(valid.shape, np.nan, dtype=np.float32) for kind in bundle['heads']}
    for batch in np.array_split(indices, max(1, (len(indices) + 49_999) // 50_000)):
        x = bundle['scaler'].transform(flat[batch])
        for kind, head in bundle['heads'].items():
            scores[kind].flat[batch] = head.predict_proba(x)[:, 1]
    return scores


def hazard_bands(valid, affine, crs):
    zones = {}
    with rasterio.open(RAW / 'grid_100m.tif') as grid, rasterio.open(RAW / 'terrain_20m.tif') as terrain:
        for kind in HAZARDS:
            src = terrain if kind in ('flood_coast', 'wildfire') else grid
            name = kind if kind == 'flood_coast' else f'{kind}:in_zone'
            zones[kind] = warp_band(src, name, valid, affine, crs)
    return zones


def diverse_finds(scores, zones, eligible):
    # Favor locally varying hazards; the blanket quake and heat layers still appear in the tags.
    local = HAZARDS[:-2]
    free = eligible.copy()
    picks = []
    yy, xx = np.ogrid[:eligible.shape[0], :eligible.shape[1]]
    for kind in CLASSES:
        if kind not in scores:
            continue
        candidate = eligible & (scores[kind] >= FIND_THRESHOLDS[kind])
        if kind == 'building':
            # Try the smaller mapped zones first, then fill with any local hazard.
            passes = [(zones[hazard] >= ZONE_THRESHOLD, 1, hazard) for hazard in local]
        else:
            passes = []
        passes.append((np.logical_or.reduce([zones[h] >= ZONE_THRESHOLD for h in local]), FIND_LIMITS[kind], None))
        count = 0
        for mask, limit, hazard in passes:
            for _ in range(min(limit, FIND_LIMITS[kind] - count)):
                selection = candidate & mask & free
                if not selection.any():
                    break
                row, col = np.unravel_index(np.argmax(np.where(selection, scores[kind], -1)), eligible.shape)
                picks.append((kind, int(row), int(col), hazard))
                free &= (yy - row) ** 2 + (xx - col) ** 2 >= 20 ** 2
                count += 1
    return picks


def write_chip(path, rgb, hazard, row, col):
    window = (slice(row - RADIUS, row + RADIUS + 1), slice(col - RADIUS, col + RADIUS + 1))
    chip = rgb[:, window[0], window[1]].transpose(1, 2, 0)
    mask = hazard[window] >= ZONE_THRESHOLD
    overlay = chip.copy()
    overlay[mask] = np.rint(.65 * chip[mask] + .35 * np.array([255, 113, 16])).astype(np.uint8)
    side = chip.shape[0] * 5
    pair = Image.new('RGB', (2 * side + 4, side), '#111827')
    for i, pixels in enumerate((chip, overlay)):
        offset = i * (side + 4)
        pair.paste(Image.fromarray(pixels).resize((side, side), Image.Resampling.NEAREST), (offset, 0))
        x, y = offset + RADIUS * 5 + 2, RADIUS * 5 + 2
        if i:
            ImageDraw.Draw(pair).rectangle((x - 5, y - 5, x + 5, y + 5), outline='white', width=1)
    pair.save(path)


def export(output, rgb, valid, test, affine, crs, scores, zones):
    with rasterio.open(output / 'predictions.tif', 'w', driver='GTiff', height=valid.shape[0],
                       width=valid.shape[1], count=len(scores), dtype='uint8', transform=affine,
                       crs=crs, nodata=255, compress='deflate', tiled=True) as out:
        for i, (kind, confidence) in enumerate(scores.items(), 1):
            out.write(np.where(valid, np.rint(np.nan_to_num(confidence) * 100), 255).astype(np.uint8), i)
            out.set_band_description(i, kind)
            out.update_tags(i, units='model score × 100; not calibrated')
        out.update_tags(scene=SCENE)
    catalogue = {h['name']: h for h in read_json(BASELINE / 'hazards.json')}
    evidence = read_json(BASELINE / 'overlays/index.json')
    picks = diverse_finds(scores, zones, test)
    if sum(kind == 'building' for kind, *_ in picks) < FIND_LIMITS['building']:
        raise ValueError('Fewer than ten high-scoring held-out building cells intersect a local hazard')
    chips = output / 'chips'
    chips.mkdir(exist_ok=True)
    features = []
    for i, (kind, row, col, zone_priority) in enumerate(picks, 1):
        ident = f'find-{i:02d}'
        hits = [hazard for hazard in HAZARDS if zones[hazard][row, col] >= ZONE_THRESHOLD]
        primary = zone_priority or hits[0]
        hits = [primary] + [h for h in hits if h != primary]
        point = dict(type='Point', coordinates=rasterio.transform.xy(affine, row, col))
        point = transform_geom(crs, 'EPSG:4326', point)
        chip = f'chips/{ident}.png'
        write_chip(output / chip, rgb, zones[primary], row, col)
        props = dict(class_name=kind, confidence=round(float(scores[kind][row, col]), 5),
                     hazard=primary, hazard_scenario=catalogue[primary]['worst_case'], chip=chip,
                     held_out=True, hazards=[dict(layer=h, share=float(zones[h][row, col]),
                                                  export_cell_m=evidence[h]['cell_m'],
                                                  source_call_id=evidence[h]['call_id'],
                                                  source_file=hazard_file(h),
                                                  source_band=hazard_band_name(h)) for h in hits])
        features.append(dict(type='Feature', id=ident, geometry=point, properties=props))
    write_json(output / 'finds.geojson', dict(type='FeatureCollection', features=features))
    lines = ['# Judge’s ten: Sentinel-2 detections in PangeAI hazard zones', '',
             'Left: unmarked RGB. Right: the same 330 m chip, orange where the **primary** PangeAI '
             'hazard has zone share ≥ 0.5 and a white box at the model detection. Scores are not calibrated.',
             '', 'The first ten entries are building detections. Any additional entries are exploratory.', '']
    for f in features:
        p = f['properties']
        lon, lat = f['geometry']['coordinates']
        lines.extend([f"### {f['id']}: {p['class_name'].replace('_', ' ')} · {p['confidence']:.1%}", '',
                      f"{lat:.6f}, {lon:.6f} · **{p['hazard']}** ({p['hazard_scenario']}) · "
                      f'[coordinates on map](https://www.openstreetmap.org/?mlat={lat:.6f}&mlon={lon:.6f}#map=17/{lat:.6f}/{lon:.6f})',
                      '', f"![Sentinel-2 and hazard mask at {f['id']}]({p['chip']})", ''])
    (output / 'JUDGES.md').write_text('\n'.join(lines))
    return features


def hazard_file(kind):
    return 'data/raw/terrain_20m.tif' if kind in ('flood_coast', 'wildfire') else 'data/raw/grid_100m.tif'


def hazard_band_name(kind):
    return kind if kind == 'flood_coast' else f'{kind}:in_zone'


def write_receipts(scene, output, train, test, valid, finds):
    raw_manifest = read_json(RAW / 'manifest.json')
    sources = {row['path']: {k: row[k] for k in ('call_id', 'tool', 'sha256')} for row in raw_manifest
               if row['path'].split('/')[-1] in ('grid_100m.tif', 'buildings.geojson', 's2_scene.tif')
               or row['path'].startswith('data/raw/terrain_')}
    sources['data/raw/s2_scene.tif'].update(scene_id=SCENE, acquisition_utc=SCENE_DATE, public_cog=VISUAL)
    sources['data/raw/boundary_mainland.geojson'] = dict(call_id='2a149cb10c76089b', tool='save_shapes',
                                                       sha256=digest(RAW / 'boundary_mainland.geojson'))
    terrain_ids = [row['call_id'] for row in raw_manifest if row['path'].startswith('data/raw/terrain_')]
    sources['data/raw/terrain_20m.tif'] = dict(call_id=terrain_ids, tool='export_grid',
                                              sha256=digest(RAW / 'terrain_20m.tif'),
                                              step='Mosaic four 20 m grids with scripts/prepare_raw.py')
    sources[str(LAND.relative_to(ROOT))] = dict(call_id='104b936a25f56717', tool='export_grid',
                                               sha256=digest(LAND),
                                               log='data/call_log.jsonl; historical name energy_land_100m.tif')
    catalog = 'twin/public/data/baseline/hazards.json'
    overlay_index = 'twin/public/data/baseline/overlays/index.json'
    sources[catalog] = dict(call_id='e4ed8844b6adfe00', tool='list_layers')
    scene_and_boundary = ['data/raw/s2_scene.tif', 'data/raw/boundary_mainland.geojson']
    label_steps = {
        'pretraining': dict(file='data/raw/grid_100m.tif', band='built_surface',
                            step='Nearest-neighbour warp; positive ≥ 1500 m²/ha, negative ≤ 50 m²/ha'),
        'building': dict(file='data/raw/buildings.geojson',
                         step='Rasterize footprint area at 2.5 m then aggregate to 10 m; positive ≥ 18.75%, negative zero'),
        'populated_built_area': dict(file='data/raw/grid_100m.tif', bands=['population', 'built_surface'],
                                    step='Nearest-neighbour warp; positive ≥ 15 people/ha and ≥ 800 built m²/ha; '
                                         'negative ≤ 1 person/ha and ≤ 400 built m²/ha'),
        'vegetated_land': dict(file=str(LAND.relative_to(ROOT)), bands=[f'land_cover:{k}' for k in VEGETATION],
                               step='Nearest-neighbour warp and sum class shares; positive ≥ 80%, negative ≤ 5%'),
    }
    numbers = [
        dict(output='metrics.json#/training_core_pixels and #/held_out_core_pixels',
             values={'train': int(train.sum()), 'held_out': int(test.sum())}, files=scene_and_boundary,
             step=f'Mask RGB nodata and mainland; alternate {BLOCK}-pixel blocks with an {BUFFER}-pixel edge buffer'),
        dict(output='metrics.json#/per_class/<class>/*', files=scene_and_boundary + ['checkpoint.joblib'],
             step='Use the class-specific label steps below. Count labelled train/test pixels; compare pretrained and '
                  'fine-tuned scores to the held-out labels for AP; threshold scores at 0.5 for the classification report.'),
        dict(output='predictions.tif and predicted pixel count', value=int(valid.sum()),
             files=scene_and_boundary + ['checkpoint.joblib'],
             step='Score every valid mainland RGB pixel with each head; round scores × 100 in the raster (255 nodata)'),
        dict(output='finds.geojson feature count and JUDGES.md', value=len(finds),
             counts_by_class={kind: sum(f['properties']['class_name'] == kind for f in finds) for kind in CLASSES},
             score_thresholds=FIND_THRESHOLDS,
             files=['predictions.tif', 'data/raw/grid_100m.tif', 'data/raw/terrain_20m.tif'],
             step='Rank unrounded scores within held-out local hazard cells, apply class score thresholds and 200 m '
                  'separation, then count the selected points.'),
        dict(output='finds.geojson#/features/*/geometry/coordinates and properties/confidence',
             files=['predictions.tif', 'checkpoint.joblib', 'data/raw/s2_scene.tif'],
             step='Transform the 10 m pixel centre to WGS84; export the uncalibrated class-head score rounded to 5 decimals.'),
        dict(output='finds.geojson#/features/*/properties/hazards/* and hazard_scenario',
             files=['data/raw/grid_100m.tif', 'data/raw/terrain_20m.tif', overlay_index, catalog],
             step='Nearest-neighbour warp the per-hit source_file/source_band to the RGB grid; record shares ≥ 0.5. '
                  'Read export cell size from the overlay index and scenario from the layer catalogue.'),
        dict(output='chips/find-*.png', files=['data/raw/s2_scene.tif', 'finds.geojson',
                                               'data/raw/grid_100m.tif', 'data/raw/terrain_20m.tif'],
             step='Crop 33 × 33 RGB pixels; duplicate with the primary hazard mask and mark the centre; enlarge 5×.'),
    ]
    write_json(output / 'receipts.json', dict(sources=sources, local_scene=str(scene.relative_to(ROOT))
               if scene.is_relative_to(ROOT) else scene.name, label_steps=label_steps, numbers=numbers))


def run(scene, output, predict_only):
    output.mkdir(parents=True, exist_ok=True)
    rgb, valid, affine, crs = scene_crop(scene_file(scene))
    features = image_features(rgb)
    train, test = split_masks(valid.shape, valid)
    checkpoint = output / 'checkpoint.joblib'
    if predict_only:
        bundle = joblib.load(checkpoint)
    else:
        weak, targets = labels(valid, affine, crs)
        bundle, metrics = fit(features, train, test, weak, targets)
        joblib.dump(bundle, checkpoint, compress=3)
        write_json(output / 'metrics.json', dict(scene=SCENE, sklearn=sklearn.__version__, seed=SEED,
                   training_core_pixels=int(train.sum()), held_out_core_pixels=int(test.sum()),
                   per_class=metrics, sources=dict(raw_manifest='data/raw/manifest.json',
                   receipts='receipts.json')))
        for kind, row in metrics.items():
            ap = row['average_precision']
            positive = row['report']['positive']
            print(f"{kind}: held-out AP {ap if ap is None else round(ap, 3)}, "
                  f"precision {positive['precision']:.3f}, recall {positive['recall']:.3f}, "
                  f"{int(positive['support']):,} positive pixels", flush=True)
    scores = predict(features, valid, bundle)
    finds = export(output, rgb, valid, test, affine, crs, scores, hazard_bands(valid, affine, crs))
    write_receipts(scene, output, train, test, valid, finds)
    print(f'{int(valid.sum()):,} mainland pixels predicted; {len(finds)} hazard finds in {output}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scene', type=Path, default=RAW / 's2_scene.tif')
    parser.add_argument('--output', type=Path, default=HERE / 'results')
    parser.add_argument('--predict-only', action='store_true', help='Use the existing trusted checkpoint in --output')
    args = parser.parse_args()
    run(args.scene, args.output, args.predict_only)
