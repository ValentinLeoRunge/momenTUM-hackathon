"""Add connected civic commons and maintainable ravines to the accepted city."""
import argparse
import asyncio
import math
import shutil
import sys
from pathlib import Path

import numpy as np
import rasterio
import shapely
from rasterio.mask import mask
from shapely.affinity import translate
from shapely.geometry import LineString, Point, box, mapping, shape
from shapely.ops import nearest_points

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.files import ROOT, UTOPIAS, load, write
from backend.geoio import boundary, design_area, feature, lonlat, metric
from backend.geometry import parts, validate_city_features
from backend.pangeai import PangeAI
from backend.rounds import grade, publish_state, rebuild
from backend.store import Store
from scripts.civic_programs import PROFILES, commons_scene
from scripts.build_terrace_market_round import grade_plaza_deck
from scripts.build_transit_refuge_round import GREEN, INK, IVORY, LEAF, SOLAR, TERRACOTTA, WALK, WAYFINDING, volume

ROUND = 6
PARENT = '41454ffaf4d7efb7'
ANALYSIS = 'e0926659-d872-4345-bbdb-4ff97014b884'
SAVED = UTOPIAS / 'current-best'
WORK = ROOT / 'log/utopia-work/civic-round'
REQUEST = {'goal': 'quality', 'issue': None,
           'text': 'Revise the four commons into distinct microcommunities: Western market and family support, Northeastern daily services, Central care and learning, and Southern commuter services. Retain city-contained sites, shared refuge approaches and basic amenities; define local service-yard loads.',
           'constraints': {'max_relocated_share': None, 'keep_historic_core': False}}
REPLY = {'headline': 'Four commons with distinct neighborhood roles', 'approach': 'unscored_only',
         'explanation': 'Western supports the existing family market; Northeastern offers food and daily services; Central prioritizes care and quiet learning; Southern supports commuters. All keep play, toilets, shade, seating and protected station approaches. Local backup yards identify their intended loads separately from the existing refuge microgrids.',
         'limits': 'Exposure counts remain unchanged. Community demand, accessibility, crowding, service autonomy and ravine performance require further evidence.'}


def choose_sites(active):
    city = metric(design_area())
    occupied = shapely.union_all([metric(shape(f['geometry'])) for f in active
        if f['properties']['effect_class'] == 'house' or f['properties'].get('design_kind') in
        ('terrace_market', 'market_connection', 'feeder_stop', 'convertible_interchange')])
    sites = []
    with rasterio.open(ROOT / 'data/raw/terrain_20m.tif') as dem:
        for hub in [f for f in active if f['properties'].get('design_kind') == 'convertible_interchange']:
            anchor = metric(shape(hub['geometry'])).representative_point()
            options = []
            for radius in (105, 135, 165, 195, 225):
                for degree in range(0, 360, 30):
                    a = math.radians(degree)
                    point = translate(anchor, radius * math.cos(a), radius * math.sin(a))
                    geom = box(point.x - 42, point.y - 40, point.x + 42, point.y + 40)
                    if not city.covers(geom) or occupied.buffer(5).intersects(geom):
                        continue
                    z = mask(dem, [mapping(lonlat(geom))], indexes=1, crop=True, filled=False)[0]
                    if z.count() < 4:
                        continue
                    spread = float(z.max() - z.min())
                    options.append((spread + radius * .012, radius, degree, geom, spread))
            if not options:
                raise ValueError(f'No empty city site beside {hub["id"]}')
            _, distance, _, geom, spread = min(options, key=lambda item: item[:3])
            sites.append(feature(hub['id'].replace('r4-interchange-', 'r6-commons-'), lonlat(geom),
                         {'parent_station': hub['id'], 'terrain_range_m': spread,
                          'station_direct_m': distance, 'siting_method': 'Minimum local terrain range among unused sites near the existing station'}))
            occupied = occupied.union(geom)
    return sites


def assemble(active, sites):
    city = metric(design_area())
    existing = {f['id']: f for f in active}
    new = []

    def add(ident, kind, title, area, scene, rationale, steps, **inputs):
        # Reject rather than trim a design whose whole geometry would leave the city.
        if not metric(boundary()).covers(area):
            raise ValueError(f'{ident} leaves Valparaíso')
        row = feature(ident, lonlat(area), {
            'intervention_id': ident, 'round': ROUND, 'type': title, 'design_kind': kind,
            'effect_class': 'none', 'scored': False, 'idea_source': 'planner',
            'addresses': ['wildfire', 'landslide', 'hot_days'],
            'answers_findings': ['civic_review', 'civic_sites'], 'rationale': rationale,
            'design_steps': steps, 'design_inputs': inputs,
            'structures': [{**s, 'geometry': mapping(lonlat(s['geometry']))} for s in scene],
        })
        validate_city_features([row])
        new.append(row)

    housing = shapely.union_all([metric(shape(f['geometry'])) for f in active if f['properties']['effect_class'] == 'house'])
    for site in sites:
        ident = site['id']
        plaza = metric(shape(site['geometry']))
        center = plaza.centroid
        station_id = site['properties']['parent_station']
        station = existing[station_id]
        name = station['properties']['type'].replace(' interchange and clean-air bay', '')
        def rect(x, y, w, h):
            return box(center.x + x - w / 2, center.y + y - h / 2,
                       center.x + x + w / 2, center.y + y + h / 2)
        scene = []
        def draw(x, y, w, h, top, color, base=0, role='civic_detail'):
            geom = rect(x, y, w, h)
            if not plaza.buffer(.001).covers(geom):
                raise ValueError(f'{ident}: {role} leaves the commons')
            scene.append({**volume(geom, top, color, base), 'role': role})
        profile = PROFILES[ident.removeprefix('r6-commons-')]
        commons_scene(draw, profile)
        grade_plaza_deck(plaza, scene)
        add(ident, 'civic_commons', name + ' civic commons', plaza, scene,
            profile['rationale'],
            [*profile['steps'],
             'Retain accessible toilets, shaded play, shared tables and protected station access',
             'Keep ordinary civic rooms separate from the existing shared refuge; access grades and capacity still need testing'],
            neighborhood_identity=profile['identity'], primary_refuge=station_id, primary_refuge_round=4,
            accessible_refuge_minutes_target=5, growth_policy='Check service, transit and suitable-refuge capacity before increasing demand',
            **site['properties'])

        room = next(s for s in station['properties']['structures'] if s['top_m'] == 6.2)
        destination = metric(shape(room['geometry']))
        aisle = rect(0, -35, 82, 6)
        start, end = nearest_points(aisle, destination)
        candidates = [LineString([start, end]), LineString([start, Point(end.x, start.y), end]),
                      LineString([start, Point(start.x, end.y), end])]
        options = [p for p in candidates if city.covers(p.buffer(2.5)) and not housing.buffer(2).intersects(p.buffer(2.5))]
        if not options:
            raise ValueError(f'{ident}: no city-contained approach avoiding housing')
        path = min(options, key=lambda p: p.length)
        passage = path.buffer(2.5, cap_style='flat', join_style='bevel')
        path_scene = [{**volume(passage, .3, WAYFINDING), 'role': 'civic_refuge_path'}]
        add(ident.replace('commons', 'refuge-link'), 'civic_connection', name + ' protected station approach', passage, path_scene,
            'A separately marked approach joins the commons aisle to the shared clean-air bay.',
            ['Keep furniture, food queues, vendor servicing and replacement-bus queues outside the passage',
             'Design gentle grades, landings, manual egress and trained assistance for wheelchair users and injured residents',
             'Test the complete route with cableways offline and a road closed before claiming accessible coverage'],
            primary_refuge=station_id, primary_refuge_round=4, accessible_refuge_minutes_target=5,
            proposed_alignment_m=round(path.length, 1), route_status='Concept alignment; grades, boarding conflicts and blackout access unverified')

        yard = rect(32, 4, 14, 12).union(rect(24, -25, 21, 10))
        service = [
            {**volume(rect(32, 4, 10, 10), .8, GREEN), 'role': 'buried_water_reserve'},
            {**volume(rect(32, 4, 3, 3), 1.8, SOLAR, .8), 'role': 'reserve_inspection_hatch'},
            {**volume(rect(24, -25, 21, 10), .4, INK), 'role': 'service_yard'},
            {**volume(rect(24, -25, 22, 11), 4.1, SOLAR, 3.7), 'role': 'service_solar_canopy'},
            {**volume(rect(22, -25, 6, 4), 2.4, GREEN, .4), 'role': 'islandable_battery'},
            {**volume(rect(30, -25, 3, 4), 2.4, WAYFINDING, .4), 'role': 'water_controls'},
        ]
        grade_plaza_deck(plaza, service)
        add(ident.replace('commons', 'lifeline'), 'civic_lifeline', name + ' water and energy service yard', yard, service,
            'Reserve local backup space for ' + ', '.join(profile['loads']) + '; protected-refuge loads remain assigned to the existing refuge microgrid.',
            ['Separate potable, fire-reserved and irrigation water and keep overflow away from unstable slopes',
             'Supply only the listed local civic loads; coordinate with the existing refuge microgrid rather than assuming another independent refuge system',
             'Keep inspection and waste pickup reachable without using the protected pedestrian aisle',
             'Size usable water, storage and filtration against simultaneous demand; no autonomy result is claimed'],
            primary_refuge=station_id, primary_refuge_round=4, intended_local_loads=profile['loads'],
            protected_refuge_power='Existing refuge microgrid; no new refuge supply or autonomy claimed',
            energy_yield='Unmodelled design', water_autonomy='Requires hydraulic sizing')

    for park in [f for f in active if f['properties'].get('design_kind') == 'ravine_park']:
        geom = metric(shape(park['geometry']))
        # Edge strips keep leisure infrastructure out of the central drainage space.
        edge = geom.difference(geom.buffer(-6))
        scene = [{**volume(edge, .35, '#AA9277'), 'role': 'ravine_maintenance_edge'}]
        recreation = geom.buffer(-9).difference(geom.buffer(-14))
        if not recreation.is_empty:
            scene.append({**volume(recreation, .2, '#B5C59B'), 'role': 'ravine_recreation_edge'})
        core = geom.buffer(-18)
        if not core.is_empty:
            scene.append({**volume(core, .12, '#689570'), 'role': 'reserved_drainage_space'})
        add(park['id'].replace('r3-ravine', 'r6-ravine-care'), 'ravine_care', 'Quebrada ' + park['id'][-2:] + ' maintenance and drainage reservation', geom, scene,
            'A visible maintenance edge and reserved central drainage space keep ravine restoration inspectable.',
            ['Reserve the central ravine for runoff and debris passage rather than buildings or gathering space',
             'Treat recreation edges as provisional; survey levels and ecology, and close paths during storm and fire warnings',
             'Provide independent maintenance access and inspectable debris interception with a safe overflow route',
             'Model outfalls, bridge bottlenecks and post-fire sediment before claiming flood or landslide protection'],
            original_park=park['id'], maintenance_access='Design reservation; road connections require network verification',
            hydraulic_capacity='Unmodelled; edge and channel are conceptual zoning')
    validate_city_features(new)
    return new


async def run(publish=False, revise=False):
    active = [f for f in load(SAVED / 'interventions.geojson')['features'] if f['properties']['round'] < ROUND]
    old = load(SAVED / 'state.json')
    parent_rounds = old['rounds'][:ROUND - 1]
    expected_head = ROUND if revise else ROUND - 1
    if publish and (old['head'] != expected_head or parent_rounds[-1]['state_ref'] != PARENT):
        raise ValueError('The accepted starting city changed')
    if revise:
        saved_sites = [{**f, 'properties': {k: f['properties']['design_inputs'][k]
                       for k in ('parent_station', 'terrain_range_m', 'station_direct_m', 'siting_method')}}
                       for f in load(SAVED / 'interventions.geojson')['features']
                       if f['properties'].get('design_kind') == 'civic_commons']
    else:
        saved_sites = None
    sites = saved_sites if saved_sites is not None else choose_sites(active)
    if len(sites) != 4:
        raise ValueError('Expected four established commons sites')
    new = assemble(active, sites)
    WORK.mkdir(parents=True, exist_ok=True)
    write(WORK / 'sites.geojson', {'type': 'FeatureCollection', 'features': sites})
    write(WORK / 'proposal.geojson', {'type': 'FeatureCollection', 'features': new})
    print(f'Prepared {len(new)} interventions; every footprint and structure is inside Valparaíso', flush=True)
    if not publish:
        return
    client = PangeAI(mode='relay', channel='civic-round')
    layers = ['wildfire', 'landslide', 'flood_river', 'flood_coast', 'liquefaction', 'quake_pga', 'slope', 'solar_pvout', 'population', 'built_surface']
    pages = await client.call('read_sites', {'sites': [{'id': f['id'], 'type': 'Feature', 'geometry': f['geometry'], 'properties': {}} for f in new],
                                           'boundary_ref': '3f0ba727d07dd132', 'layers': layers})
    observations = {s['id']: s for p in pages for s in p['payload']['sites']}
    if set(observations) != {f['id'] for f in new} or any(s['outside_boundary'] is not False for s in observations.values()):
        raise ValueError('Toolkit boundary confirmation is incomplete')
    for site in sites:
        row = observations[site['id']]
        if any(row['exposure'][h]['zone_share'] > 0 for h in ('wildfire', 'landslide', 'flood_river', 'flood_coast', 'liquefaction')):
            raise ValueError(f'{site["id"]} failed the civic-site hazard screen')
        if row['values']['built_surface']['mean'] >= 1:
            raise ValueError(f'{site["id"]} would occupy existing built surface')
    for page in pages:
        for i, row in enumerate(page['payload']['sites']):
            change = next(f for f in new if f['id'] == row['id'])
            change['properties']['boundary_check'] = {'call_id': page['call_id'],
                'source_path': f'payload.sites.{i}.outside_boundary', 'outside_boundary': False,
                'local_check': 'Full footprint and every rendered structure covered by the detailed municipal polygon'}
    shared = Store()
    with shared.lease():
        if load(SAVED / 'state.json') != old:
            raise ValueError('The starting city changed during review')
        ledger, locks = grade(new, {}, {'reply': REPLY, 'accepted_risks': []}, REQUEST, parent_rounds[-1]['ledger'], ROUND, existing=active)
        if revise:
            archive = WORK / ('prior-' + old['rounds'][-1]['state_ref'])
            if not archive.exists():
                shutil.copytree(SAVED, archive)
        ref, saves, echoes = await publish_state(client, new, PARENT, len(active))
        record = dict(round=ROUND, state_ref=ref, parent_ref=PARENT, save_call_ids=saves, echo_call_ids=echoes,
                      feature_count=len(active) + len(new), request=REQUEST, ledger=ledger, analysis_ids=[ANALYSIS], status='accepted')
        state = {'head': ROUND, 'rounds': parent_rounds + [record]}
        findings = [{'id': 'civic_review', 'kind': 'idea', 'source': 'analyst', 'issue': None, 'analysis_id': ANALYSIS,
                     'block_ids': [], 'hexes': [], 'place_names': [], 'metrics': {},
                     'text': 'PangeAI recommended distinct neighborhood commons, shared protected approaches and explicit local service loads; performance remains unverified.'},
                    {'id': 'civic_sites', 'kind': 'siting', 'source': 'toolkit', 'issue': None, 'block_ids': [], 'hexes': [],
                     'place_names': [], 'metrics': {}, 'text': 'Each complete addition passed the official toolkit boundary check; civic sites passed the mapped hazard and vacancy screen.'}]
        scratch = Store(draft=WORK / '_draft')
        with scratch.staging() as stage:
            shutil.copytree(SAVED / 'rounds', stage / 'rounds')
            rd = stage / 'rounds' / str(ROUND)
            write(rd / 'request.json', REQUEST)
            write(rd / 'feedback.json', {'based_on_round': ROUND - 1, 'findings': findings})
            write(rd / 'reasoning.json', {'author': 'User-approved microcommunity direction', 'reply': REPLY, 'locks': locks,
                  'attempts': [{'violations': []}], 'accepted_risks': [], 'boundary_policy': 'Whole geometry, including all architecture, inside official detailed municipality',
                  'revision': {'previous_state_ref': old['rounds'][-1]['state_ref'] if revise else None, 'reason': 'Distinct microcommunities approved by Max; existing sites retained'},
                  'receipts': {'state_ref': ref, 'save_call_ids': saves, 'echo_call_ids': echoes, 'site_call_ids': [p['call_id'] for p in pages]},
                  'interventions': [{k: v for k, v in f['properties'].items() if k != 'structures'} for f in new]})
            rebuild(stage, state, active + new, ledger, load(SAVED / 'issues.json'), load(SAVED / 'numbers.json'))
            scratch.validate(stage)
            scratch.replace(stage, scratch.draft)
        meta = load(SAVED / 'meta.json')
        result = scratch.save(meta['name'], 'current-best', version=meta['data_version'], model=meta['planner_model'], replace_existing=True)
        if shared.state() == old:
            shared.load_named('current-best')
        print(result, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish', action='store_true')
    parser.add_argument('--revise', action='store_true', help='Revise Round 6 from its original Round 5 parent, archiving the prior snapshot')
    args = parser.parse_args()
    asyncio.run(run(args.publish, args.revise))
