"""Add the Western Terraces weekly market to the accepted Round 4 city."""

import argparse
import asyncio
import json
import math
from functools import lru_cache
import shutil
import sys
from pathlib import Path

import mercantile
import rasterio
import shapely
from PIL import Image
from rasterio.mask import mask
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Point, box, mapping, shape
from shapely.ops import nearest_points

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.files import BASE, ROOT, UTOPIAS, load, write
from backend.geoio import design_area, feature, lonlat, metric, save
from backend.geometry import parts
from backend.pangeai import PangeAI
from backend.rounds import grade, publish_state, rebuild
from backend.store import Store
from scripts.build_transit_refuge_round import GREEN, INK, IVORY, LEAF, TERRACOTTA, WALK, WAYFINDING, volume

ROUND = 5
PARENT_REF = '651b1e7edeae495b'
SLUG = 'current-best'
ANALYSIS_ID = '25fadb42-571b-4b12-ac18-e84563fafc69'
SITE_CALL = 'ccab478008037435'
SITE_ID = 'west-plaza-1'
REFUGE = 'r4-interchange-western-terraces'
PALETTE = ('#C36D58', '#E6B859', '#4A9D9C', '#D48DA8', '#7990B5', '#EA9F64', '#83A86D', '#D17665')
REQUEST = {
    'goal': 'quality', 'issue': None,
    'text': 'Build a weekly family food-truck, dancing and film night at Western Terraces with a cable-car and late-bus itinerary.',
    'constraints': {'max_relocated_share': None, 'keep_historic_core': False},
}
REPLY = {
    'headline': 'Saturday nights on the Western Terraces',
    'approach': 'unscored_only',
    'explanation': 'A market plaza beside the interchange hosts local food trucks, shared tables, dance and outdoor cinema. The event has its own queues and service space, with late buses and a reserved route to shelter.',
    'limits': 'Residential exposure counts stay unchanged. The plaza layout and route are design inputs. Access time, event demand and evacuation performance require modeling.',
}


def site_receipt():
    log = ROOT / 'log/calls.jsonl'
    row = next(r for r in map(json.loads, log.read_text().splitlines()) if r.get('call_id') == SITE_CALL)
    feature_ref = next(s for s in row['args']['sites'] if s['id'] == SITE_ID)
    response = load(ROOT / 'log/responses' / row['response'])
    index, measured = next((i, s) for i, s in enumerate(response['payload']['sites']) if s['id'] == SITE_ID)
    return feature_ref, measured, index


def grade_plaza_deck(plaza, structures):
    # The renderer offsets each extrusion by its polygon's terrain elevation.
    # Sample the same terrain tiles so furniture and paving share one design deck.
    with rasterio.open(ROOT / 'data/raw/terrain_20m.tif') as terrain:
        surrounding = lonlat(plaza.buffer(20))
        heights = mask(terrain, [mapping(surrounding)], indexes=1, crop=True, filled=False)[0]
        deck = (float(heights.max()) + 2) * 1.3
    zoom = load(BASE / 'terrain/meta.json')['maxzoom']
    ext = 256 * 2**zoom

    @lru_cache
    def tile(x, y):
        with Image.open(BASE / 'terrain' / str(zoom) / str(x) / f'{y}.png') as png:
            return png.copy()

    def elevation_pixel(x, y):
        tile_x, col = divmod(x, 256)
        tile_y, row = divmod(y, 256)
        r, g, b, *_ = tile(tile_x, tile_y).getpixel((col, row))
        return (r * 65536 + g * 256 + b) * .1 - 10000

    for part in structures:
        point = lonlat(part['geometry'].centroid)
        wx, wy = mercantile.xy(point.x, point.y, truncate=True)
        span = 2 * math.pi * 6378137
        x, y = (wx / span + .5) * ext, (.5 - wy / span) * ext
        ix, iy = math.floor(x), math.floor(y)
        u, v = x - ix, y - iy
        ground = ((1 - v) * ((1 - u) * elevation_pixel(ix, iy) + u * elevation_pixel(ix + 1, iy))
                  + v * ((1 - u) * elevation_pixel(ix, iy + 1) + u * elevation_pixel(ix + 1, iy + 1)))
        offset = round(deck - 1.3 * ground, 2)
        part['top_m'] += offset
        if part['role'] != 'plaza':
            part['base_m'] += offset


def event_features(active, site):
    plaza = metric(shape(site['geometry']))
    center = plaza.centroid
    angle = site['properties']['candidate_angle']
    structures = []

    def orient(g):
        return translate(rotate(g, angle, origin=(0, 0)), center.x, center.y)

    def rect(x, y, width, depth):
        return box(x - width / 2, y - depth / 2, x + width / 2, y + depth / 2)

    def draw(x, y, width, depth, top, color, base=0, role='plaza_detail'):
        geom = orient(rect(x, y, width, depth))
        if not plaza.buffer(.03).covers(geom):
            raise ValueError(f'Event component leaves market footprint: {role}')
        structures.append({**volume(geom, top, color, base), 'role': role})

    unobstructed = rect(0, -28, 100, 7)
    market_layout = [
        ('Protected cross-plaza aisle', unobstructed, '#C2DDE3'),
        ('Vendor service lane', rect(0, 33, 98, 5), '#80949B'),
        ('Marked customer queues', rect(0, 17, 86, 7), '#E8C895'),
        ('Dance floor', rect(-29, 1, 19, 18), '#D9A276'),
        ('Play court', rect(35, 3, 19, 17), '#BCD6A2'),
        ('Cinema terrace', rect(-29, -17, 37, 11), '#BDACA6'),
        ('Late bus waiting terrace', rect(38, -15, 16, 14), '#AECAD1'),
    ]
    structures.append({**volume(plaza, .16, IVORY), 'role': 'plaza'})
    for role, plan, color in market_layout:
        structures.append({**volume(orient(plan), .2, color, .16), 'role': role})

    for i, x in enumerate(range(-35, 36, 10)):
        draw(x, 26, 8.1, 3.5, 3, PALETTE[i], .52, role='food_truck')
        draw(x - 1.1, 23.7, 5.5, 1.2, 2.55, IVORY, 2.22, role='vendor_awning')
        for dx in (-2.2, 2.2):
            draw(x + dx, 26.9, 1.05, 1.05, .7, INK, .16, role='truck_wheel')
        draw(x, 18.4, .3, 5.4, .24, WALK, .2, role='queue_marking')

    for y in (-6, 6):
        for x in (-13, -2, 9, 20):
            draw(x, y, 7.3, 1.45, .96, TERRACOTTA, .86, role='family_table')
            for dy in (-1.5, 1.5):
                draw(x, y + dy, 5.7, .53, .62, GREEN, .43, role='family_bench')

    draw(-43, 1, 10.5, 11, .99, TERRACOTTA, .2, role='music_stage')
    draw(-43, 1, 11, 11.5, 4.3, INK, 3.9, role='stage_canopy')
    for dy in (-4.8, 4.8):
        draw(-47, 1 + dy, .75, .75, 3.9, INK, .8, role='stage_post')
    draw(-29, -12.6, 20, .45, 5.1, INK, 1, role='cinema_frame')
    draw(-29, -12.9, 18.4, .22, 4.8, '#EFEADD', 1.3, role='cinema_screen')
    for y in (-16.1, -18.7, -21.2):
        for x in (-40, -31, -22):
            draw(x, y, 6.1, .49, .68, TERRACOTTA, .25, role='cinema_seating')

    draw(35, 3, 11, 8, 3.65, '#F2C26B', 3.35, role='play_canopy')
    draw(35, 4, 4, 4, .69, '#80B582', .2, role='play_terrace')
    for x, y in ((28, 8), (42, 8), (41, -3), (27, -3)):
        draw(x, y, 1.35, 1.35, 1.7, TERRACOTTA, .2, role='play_element')
    for x in (29, 41):
        draw(x, -14, 5.8, .65, .7, TERRACOTTA, .2, role='waiting_bench')
    draw(37, -17, 13, 5.3, 3.5, '#3C7687', 3.15, role='waiting_shelter')
    for x in (43, 44.3):
        draw(x, -13, 1, 1, 1.1, GREEN if x == 43 else INK, .2, role='sorted_bins')
    draw(14, -17, 10, 5.3, 3.1, '#B09279', .2, role='accessible_restrooms')
    for x in (-47, -10, 24, 47):
        draw(x, 10, 2.5, 2.5, .81, GREEN, .2, role='planter')
        draw(x, 10, .42, .42, 2.6, TERRACOTTA, .8, role='tree_trunk')
        draw(x, 10, 4.2, 4.8, 4.2, LEAF, 2.6, role='tree_canopy')

    # Furniture and queues cannot occupy the marked permanent refuge aisle.
    clear = orient(unobstructed)
    for obj in structures:
        if obj['role'] in ('plaza', 'Protected cross-plaza aisle'):
            continue
        if obj['geometry'].intersection(clear).area > .01:
            raise ValueError(f'Plaza component blocks the clear aisle: {obj["role"]}')
    grade_plaza_deck(plaza, structures)

    station = next(f for f in active if f['id'] == REFUGE)
    roof = next(s for s in station['properties']['structures'] if s['top_m'] == 6.2)
    pavilion = metric(shape(roof['geometry']))
    nodes = [orient(Point(x, y)) for x, y in [(43, -28), (51, -28), (53, -76), (79, -86)]]
    apron = nearest_points(nodes[-1], pavilion.buffer(4).boundary)[1]
    route = LineString([*nodes, apron])
    connector = route.buffer(2.5, cap_style='flat', join_style='bevel')
    platforms = [metric(shape(s['geometry'])) for s in station['properties']['structures'] if s['top_m'] == .35]
    if connector.intersection(shapely.union_all(platforms)).area > .01:
        raise ValueError('The protected passage crosses an interchange boarding platform')
    geometry = shapely.union_all(parts(plaza))
    connector = shapely.union_all(parts(connector.intersection(metric(design_area()))))
    passage = {
        'type': 'Market refuge and late bus connection', 'design_kind': 'market_connection',
        'rationale': 'A clearly marked passage links the plaza with the existing Western Terraces interchange.',
        'design_steps': [
            'Keep the marked passage open through setup, trading and dispersal',
            'Stage late and replacement buses away from the protected route',
            'Provide an independent assisted boarding point and test wheelchair travel with one closure',
        ],
        'design_inputs': {'primary_refuge': REFUGE, 'primary_refuge_round': 4,
                          'accessible_refuge_minutes_target': 5, 'proposed_alignment_m': round(route.length, 1)},
        'structures': [{**volume(connector, .26, WAYFINDING), 'role': 'clear_refuge_route'}],
    }
    market = {
        'type': 'Sábados en la Terraza Oeste', 'design_kind': 'terrace_market',
        'rationale': 'On Saturday evenings, the western terrace becomes a family market with shared meals, dancing and an outdoor film.',
        'design_steps': [
            'Open eight electric food-truck pitches with affordable rotating slots for Valparaíso vendors',
            'Hold family hours from 17:30 with shared tables, visible play and accessible restrooms',
            'Stagger the music and film changeover, and finish at 22:30 with district-coded late buses already staged',
            'Keep vendor operations, passenger queues and the protected aisle physically separate',
            'Run the cable and bus itinerary with the same accessible fallback when a cableway closes',
        ],
        'design_inputs': {'primary_refuge': REFUGE, 'primary_refuge_round': 4, 'accessible_refuge_minutes_target': 5,
                          'event_schedule': 'Saturdays, 17:30–22:30', 'food_truck_pitches': 8},
        'structures': structures,
    }

    def change(ident, area, p):
        return feature(ident, lonlat(area), {
            **p, 'intervention_id': ident, 'round': ROUND, 'effect_class': 'none', 'scored': False,
            'idea_source': 'planner', 'addresses': ['wildfire', 'hot_days'],
            'answers_findings': ['market_review', 'market_siting'],
            'structures': [{**part, 'geometry': mapping(lonlat(part['geometry']))} for part in p['structures']],
        })

    return [change('r5-west-terrace-market', geometry, market),
            change('r5-west-market-refuge-link', connector, passage)]


async def publish():
    shared = Store()
    saved = UTOPIAS / SLUG
    client = PangeAI(mode='relay', channel='terrace-market-round')
    with shared.lease():
        old = load(saved / 'state.json')
        prior = old['rounds'][old['head'] - 1]
        if prior['state_ref'] != PARENT_REF:
            raise ValueError('The approved Round 4 state changed')
        active = load(saved / 'interventions.geojson')['features']
        site, measured, row = site_receipt()
        avoid = ('wildfire', 'landslide', 'flood_river', 'flood_coast', 'liquefaction')
        if measured['outside_boundary'] or any(measured['exposure'][h]['zone_share'] != 0 for h in avoid):
            raise ValueError('Market site fails the mapped hazard screen')
        new = event_features(active, site)
        ledger, locks = grade(new, {}, {'reply': REPLY, 'accepted_risks': []},
                              REQUEST, prior['ledger'], ROUND, existing=active)
        if any(ledger[k]['value'] != v['value'] for k, v in prior['ledger'].items() if not k.startswith('delta.')):
            raise ValueError('Round 5 visual design changed a graded quantity')
        print('Publishing the market plaza and independent refuge passage', flush=True)
        ref, saves, echoes = await publish_state(client, new, PARENT_REF, len(active))
        record = {'round': ROUND, 'state_ref': ref, 'parent_ref': PARENT_REF,
                  'save_call_ids': saves, 'echo_call_ids': echoes, 'feature_count': len(active) + len(new),
                  'request': REQUEST, 'ledger': ledger, 'analysis_ids': [ANALYSIS_ID], 'status': 'accepted'}
        state = {'head': ROUND, 'rounds': old['rounds'][:old['head']] + [record]}
        cases = {
            'early_family_hour': 'Food lines stay out of the family loop and play is visible from shared tables.',
            'programme_change': 'The film and stage releases are staggered and the vendor service lane stays separate.',
            'cable_outage': 'The sheltered waiting terrace feeds district-coded replacement buses beyond the refuge route.',
            'blackout_smoke': 'The plaza pauses and sends people along the lit passage to the separate shared refuge.',
        }
        findings = [
            {'id': 'market_review', 'kind': 'tabletop_review', 'source': 'analyst', 'issue': None,
             'analysis_id': ANALYSIS_ID, 'block_ids': [], 'hexes': [], 'place_names': ['Western Terraces'], 'metrics': {},
             'text': 'PangeAI flagged queue spillover and overlapping event, boarding and refuge movements.'},
            {'id': 'market_siting', 'kind': 'site_screen', 'source': 'toolkit', 'issue': None, 'block_ids': [],
             'hexes': [], 'place_names': ['Western Terraces'], 'text': 'Toolkit readings cover the plaza footprint.',
             'metrics': {'terrain_slope': {'value': measured['values']['slope']['mean'], 'unit': '°',
                                           'source_path': f'payload.sites.{row}.values.slope.mean', 'call_id': SITE_CALL}}},
        ]
        scratch = Store(draft=ROOT / 'log/utopia-work/terrace-market/_draft')
        with scratch.staging() as staging:
            shutil.copytree(saved / 'rounds', staging / 'rounds')
            rd = staging / 'rounds' / str(ROUND)
            write(rd / 'request.json', REQUEST)
            write(rd / 'feedback.json', {'based_on_round': ROUND - 1, 'findings': findings})
            write(rd / 'reasoning.json', {'author': 'User-led Western Terraces design', 'reply': REPLY,
                    'locks': locks, 'attempts': [{'violations': []}], 'accepted_risks': [], 'tabletop_cases': cases,
                    'receipts': {'state_ref': ref, 'save_call_ids': saves, 'echo_call_ids': echoes, 'site_call_ids': [SITE_CALL]},
                    'interventions': [{k: v for k, v in f['properties'].items() if k != 'structures'} for f in new]})
            rebuild(staging, state, active + new, ledger, load(saved / 'issues.json'), load(saved / 'numbers.json'))
            scratch.validate(staging)
            scratch.replace(staging, scratch.draft)
        meta = load(saved / 'meta.json')
        result = scratch.save(meta['name'], SLUG, version=meta['data_version'], model=meta['planner_model'],
                              replace_existing=True)
        if shared.state() == old:
            shared.load_named(SLUG)
        print(result, flush=True)


def refresh_visuals():
    shared = Store()
    saved = UTOPIAS / SLUG
    with shared.lease():
        old = load(saved / 'state.json')
        if old['head'] != ROUND or old['rounds'][-1].get('parent_ref') != PARENT_REF:
            raise ValueError('The expected market round is not the saved head')
        interventions = load(saved / 'interventions.geojson')
        active = [f for f in interventions['features'] if f['properties']['round'] < ROUND]
        site, _, _ = site_receipt()
        current = {f['id']: f for f in interventions['features'] if f['properties']['round'] == ROUND}
        revised = event_features(active, site)
        if set(current) != {f['id'] for f in revised}:
            raise ValueError('Visual rebuild changed the market footprint inventory')
        for f in revised:
            current[f['id']]['properties']['structures'] = f['properties']['structures']
        with shared.staging() as stage:
            shutil.copytree(saved, stage, dirs_exist_ok=True)
            save(stage / 'interventions.geojson', interventions)
            shared.validate_saved(stage, SLUG)
            shared.replace(stage, saved)
        if shared.state() == old:
            shared.load_named(SLUG)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--check', action='store_true', help='Build and check the site layout without publishing it')
    action.add_argument('--refresh-visuals', action='store_true', help='Refresh the saved architecture without changing its ledger')
    options = parser.parse_args()
    if options.check:
        site, _, _ = site_receipt()
        active = load(UTOPIAS / SLUG / 'interventions.geojson')['features']
        print([(f['id'], len(f['properties']['structures'])) for f in event_features(active, site)])
    elif options.refresh_visuals:
        refresh_visuals()
    else:
        asyncio.run(publish())
