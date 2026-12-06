"""Measure held-out new-built-surface evidence outside the mapped footprint export."""
import json

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Patch
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.warp import transform_geom
import shapely

from model import satellite as base
from model.advanced.publish import (
    CHANGE_JOIN_RADIUS, FIND_MAX_SD, FIND_MIN_PIXELS, FIND_MIN_SCORE, block_grid, connected_support,
)

HAZARDS = {'wildfire': ('Wildfire', '#f6a33b'), 'landslide': ('Landslide', '#57bded')}
DETECTION = '#fd3d7a'
SQM_PER_HA = 10_000
REFERENCE_MIN_PEOPLE = 15
REFERENCE_MIN_BUILT = 800


def unmapped_support(score, sd, held, water, mapped):
    # Require the whole quantization interval to pass; exact boundary bins are ambiguous.
    eligible = held & ~water & ~mapped & (score > FIND_MIN_SCORE) & (sd < FIND_MAX_SD)
    groups, _ = connected_support(eligible, CHANGE_JOIN_RADIUS)
    sizes = np.bincount(groups.ravel())
    sizes[0] = 0
    return sizes[groups] >= FIND_MIN_PIXELS


def footprint_reference(valid, affine, crs):
    features = base.read_json(base.RAW / 'buildings.geojson')['features']
    projected = transform_geom('EPSG:4326', crs, [f['geometry'] for f in features])
    mapped = rasterize(projected, transform=affine, out_shape=valid.shape, all_touched=True, dtype='uint8')
    footprints = shapely.from_geojson([json.dumps(g) for g in projected])
    areas = shapely.area(footprints)
    areas = areas[np.isfinite(areas) & (areas > 0)]
    return mapped.astype(bool), float(np.median(areas)), len(areas)


def zone_statistics(support, screened, zones, valid, built, population, pixel_m2, median_footprint):
    result = {}
    for kind in HAZARDS:
        zone = valid & zones[kind]
        settled = zone & (population >= REFERENCE_MIN_PEOPLE) & (built >= REFERENCE_MIN_BUILT)
        # GHSL exports built m² per hectare (not the area of the warped 10 m pixel).
        typical_share = float(np.median(np.clip(built[settled] / SQM_PER_HA, 0, 1))) if settled.any() else None
        cells = int((support & zone).sum())
        area_m2 = cells * pixel_m2
        result[kind] = dict(candidate_cells=cells, candidate_area_ha=area_m2 / SQM_PER_HA,
                            mainland_zone_cells=int(zone.sum()), screened_zone_cells=int((screened & zone).sum()),
                            reference_settled_cells=int(settled.sum()), reference_built_share=typical_share,
                            home_footprint_equivalents=round(area_m2 * typical_share / median_footprint)
                            if typical_share is not None else None)
    return result


def map_png(path, rgb, valid, support, zones, stats, affine):
    yy, xx = np.nonzero(support & (zones['wildfire'] | zones['landslide']))
    if not len(xx):
        yy, xx = np.nonzero(valid)
    h, w = valid.shape
    y0, y1 = max(0, yy.min() - 75), min(h, yy.max() + 76)
    x0, x1 = max(0, xx.min() - 75), min(w, xx.max() + 76)
    crop = np.s_[y0:y1, x0:x1]
    background = rgb.transpose(1, 2, 0)[crop].astype(np.float32) / 255 * .57
    background[~valid[crop]] *= .5
    fig = Figure(figsize=(12, 6.6), facecolor='#101a28')
    FigureCanvasAgg(fig)
    color = lambda hex_value: np.array(list(bytes.fromhex(hex_value[1:]))) / 255
    fig.text(.045, .948, 'New built-surface candidates outside mapped footprints', size=19,
             weight='bold', color='white')
    fig.text(.045, .9, 'Mainland Valparaíso   •   Sentinel-2: April 2019 → May 2026   •   Held-out change evidence',
             size=11, color='#b7c8dd')
    for i, (kind, (name, tint)) in enumerate(HAZARDS.items()):
        ax = fig.add_axes((.045 + i * .47, .161, .445, .64), anchor='N')
        mask = zones[kind][crop]
        tiles = background.copy()
        tiles[mask] = tiles[mask] * .67 + color(tint) * .33
        tiles[mask & support[crop]] = color(DETECTION)
        ax.imshow(tiles, interpolation='nearest')
        ax.set_axis_off()
        ax.set_title(f"{name}  |  {stats[kind]['candidate_area_ha']:.2f} ha of candidate cells",
                     loc='left', color='white', size=12, pad=8)
        ax.legend(handles=[Patch(facecolor=tint, label=f'{name} zone'),
                           Patch(facecolor=DETECTION, label='Candidate cells')],
                  loc='lower right', fontsize=8, framealpha=.94)
        bar = 1000 / abs(affine.a)
        ax.plot([18, 18 + bar], [y1-y0-23]*2, color='white', linewidth=2)
        ax.text(18 + bar/2, y1-y0-32, '1 km', ha='center', color='white', size=8)
    fig.text(.045, .087, 'North up  •  Hazard totals overlap  •  Candidate pixels are not verified buildings.',
             size=10, color='#d3ddea')
    fig.text(.045, .052, 'Sources: Copernicus Sentinel-2, PangeAI hazard exports, and the repo’s Overture footprint export.',
             size=9, color='#9eb3ca')
    fig.savefig(path, dpi=180)


def judge_section(report):
    lines = ['## Headline finding', '',
             'High-scoring 2019–2026 new built-surface candidates outside the checked-in Overture footprints:', '',
             '| Hazard | Candidate area | Estimated home-footprint equivalents |',
             '| --- | ---: | ---: |']
    for kind, (name, _) in HAZARDS.items():
        values = report['by_hazard'][kind]
        estimate = values['home_footprint_equivalents']
        lines.append(f"| {name} | {values['candidate_area_ha']:.2f} ha | "
                     f"{f'{estimate:,}' if estimate is not None else 'n/a'} |")
    lines.extend(['',
                  f"**{report['intersection']['candidate_area_ha']:.2f} ha** falls in both zones; do not add the totals.",
                  'The home-equivalent estimate assumes the same building coverage as existing settled cells '
                  'in each zone and one median mapped footprint per home. It is not a count of new homes. '
                  'The polygons may represent roads, other surfaces, or false positives; missing Overture footprints '
                  'do not show that a site was unpermitted or that it is missing from an official inventory. '
                  'The screen does not extrapolate to clouds or validation margins.', '',
                  '![Map of candidate cells in wildfire and landslide zones](results/headline.png)', '',
                  '[Numbers, assumptions, and source receipts](results/headline.json). This analysis is separate '
                  'from the judge sampling pool.', ''])
    return lines


def run(output, rgb, valid, water, hazard_bands, affine, crs):
    change = output / 'change.tif'
    with rasterio.open(change) as ds:
        if (ds.shape, ds.transform, ds.crs) != (valid.shape, affine, crs):
            raise ValueError('Change raster does not align with the mainland imagery grid')
        names = ds.descriptions
        score_band = names.index('new_built_surface') + 1
        sd_band = names.index('new_built_surface_dropout_sd') + 1
        score = ds.read(score_band) * ds.scales[score_band - 1]
        sd = ds.read(sd_band) * ds.scales[sd_band - 1]
        held = (ds.read_masks(score_band) != 0) & (ds.read_masks(sd_band) != 0)
    _, core, _ = block_grid(valid.shape)
    held &= valid & core
    mapped, median_area, footprint_count = footprint_reference(valid, affine, crs)
    support = unmapped_support(score, sd, held, water, mapped)
    zones = {kind: valid & (hazard_bands[kind] >= base.ZONE_THRESHOLD) for kind in HAZARDS}
    with rasterio.open(base.RAW / 'grid_100m.tif') as src:
        built = base.warp_band(src, 'built_surface', valid, affine, crs)
        population = base.warp_band(src, 'population', valid, affine, crs)
    cell_area = abs(affine.determinant)
    overlap = int((support & zones['wildfire'] & zones['landslide']).sum())
    stats = zone_statistics(support, held & ~water, zones, valid, built, population, cell_area, median_area)
    imagery = base.read_json(output / 'receipts.json')['imagery']
    report = dict(
        study='Mainland Valparaíso: held-out new built-surface candidates outside the checked-in footprint export',
        scenes={kind: imagery[kind]['acquired_utc'] for kind in ('archive', 'current')},
        crs=str(crs), pixel_area_m2=cell_area,
        rules=dict(score_min_exclusive=FIND_MIN_SCORE, dropout_sd_max_exclusive=FIND_MAX_SD,
                   min_group_cells=FIND_MIN_PIXELS, join_radius_px=CHANGE_JOIN_RADIUS,
                   min_hazard_share=base.ZONE_THRESHOLD, reference_min_people_per_ha=REFERENCE_MIN_PEOPLE,
                   reference_min_built_m2_per_ha=REFERENCE_MIN_BUILT),
        median_exported_footprint_m2=median_area, exported_footprint_count=footprint_count,
        by_hazard=stats, intersection=dict(candidate_cells=overlap, candidate_area_ha=overlap * cell_area / SQM_PER_HA),
        receipts={
            'change score, held-out and water screens': dict(
                files=['model/advanced/results/change.tif', 'model/advanced/results/receipts.json',
                       'model/advanced/publish.py', 'data/derived/mainland_land_100m.tif'],
                step='Decode score and dropout SD using the GeoTIFF scale and nodata masks. Keep paired clear '
                     'held-out mainland core cells. Use the same two-date SCL, spectral and land-cover water '
                     'mask as publish.py. Require stored score >0.90 and SD <0.10 so rounding cannot admit '
                     'scores below 0.90 or SD at/above 0.10.'),
            'export coverage and footprint median': dict(
                files=['data/raw/buildings.geojson', 'data/raw/manifest.json'],
                step='Project Overture export to the change CRS (metres). Exclude every 10 m cell touched '
                     'by any footprint. Compute the unweighted median area of finite positive-area footprints '
                     'in the supplied export; no building-use labels are available.'),
            'zone cells, candidate area and overlap': dict(
                files=[base.hazard_file('wildfire'), base.hazard_file('landslide'),
                       'data/raw/boundary_mainland.geojson', 'model/advanced/results/change.tif'],
                bands={kind: base.hazard_band_name(kind) for kind in HAZARDS},
                step='Group eligible unmapped cells by temporary dilation; count only original support in groups '
                     'of at least 30 pixels. Nearest-neighbour warp the two hazard shares to the imagery grid; '
                     'count candidate cells in each >=0.5 zone and their intersection. Multiply by the affine '
                     'pixel area (m²) and divide by 10,000. Screened zone cells have paired held-out scores '
                     'and pass water exclusion, before score, footprint and component gates.'),
            'home footprint equivalents': dict(
                files=['data/raw/grid_100m.tif', 'data/raw/buildings.geojson', 'docs/layers.md'],
                step='In each zone, nearest-neighbour warp GHSL population and built_surface. Use the median '
                     'built area share (built m² per hectare / 10,000, clipped to [0, 1]) across zone grid cells '
                     'with >=15 people/ha and >=800 built m²/ha. Multiply candidate m² by that share and divide '
                     'by the median Overture footprint, assuming one such footprint per home. Round to nearest '
                     'whole equivalent, not an observed or validated count.'),
            'map': dict(files=['model/advanced/results/receipts.json', 'model/advanced/results/change.tif',
                               base.hazard_file('wildfire'), base.hazard_file('landslide')],
                        step='Render the May 2026 aligned Sentinel-2 RGB with each hazard mask and its counted cells.'),
        },
    )
    base.write_json(output / 'headline.json', report)
    map_png(output / 'headline.png', rgb, valid, support, zones, stats, affine)
    return report
