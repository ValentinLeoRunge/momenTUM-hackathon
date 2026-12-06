"""Build the Round 4 transit and refuge scene on the accepted Round 3 city."""

import argparse
import asyncio
import shutil
import sys
from pathlib import Path

import shapely
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Point, box, mapping, shape
from shapely.ops import nearest_points

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.files import ROOT, UTOPIAS, load, write
from backend.geoio import boundary, feature, lonlat, metric
from backend.geometry import parts
from backend.pangeai import PangeAI
from backend.rounds import grade, publish_state, rebuild
from backend.store import Store
from backend.utopia_build import slabs

ROUND = 4
PARENT_REF = '430d31523e64d034'
SLUG = 'current-best'
INK = '#234B59'
GLAZING = '#70BCCB'
IVORY = '#E3D8BC'
TERRACOTTA = '#CE795B'
GREEN = '#57815B'
LEAF = '#91B477'
SOLAR = '#2A5871'
WALK = '#EEBD71'
WAYFINDING = '#52BBE4'
REQUEST = {
    'goal': 'safety', 'issue': None,
    'text': 'Build the finished transit network, convertible cleaner-air stops, shared accessible waterfront refuges and planted terraced housing.',
    'constraints': {'max_relocated_share': None, 'keep_historic_core': False},
}
REPLY = {
    'headline': 'Garden terraces and stations that turn into refuges',
    'approach': 'unscored_only',
    'explanation': 'Shaded stations connect the terraces to the plan. Inland waiting bays close for cleaner air, while waterfront platforms lead to raised public refuges. Roof gardens, solar canopies and stepped towers shape the new districts.',
    'limits': 'Residential exposure counts stay unchanged. Building heights in the architecture layer, refuge timing and emergency performance are design assumptions.',
}
LOWER_STATIONS = (
    ('torpederas', 'Las Torpederas', (-71.64233, -33.02317), 35),
    ('puerto', 'Puerto', (-71.62537, -33.03665), -32),
    ('almendral', 'Almendral–Francia', (-71.61209, -33.04389), 0),
    ('portales', 'Barón–Portales', (-71.59319, -33.03405), 18),
)


def rectangle(point, width, depth, angle=0, dx=0, dy=0):
    geom = box(dx - width / 2, dy - depth / 2, dx + width / 2, dy + depth / 2)
    return translate(rotate(geom, angle, origin=(0, 0)), point.x, point.y)


def strip(nodes, width):
    return LineString(nodes).buffer(width / 2, cap_style='flat', join_style='bevel')


def volume(geometry, top, color, base=0, *, glazed=False, mode='always'):
    return {'geometry': geometry, 'top_m': top, 'base_m': base, 'color': color, 'glazed': glazed, 'mode': mode}


def interventions(previous, city):
    housing = sorted(
        (f for f in previous if f['properties']['effect_class'] == 'house' and f['properties']['round'] == 3),
        key=lambda f: f['id'],
    )
    hubs = [f for f in previous if f['properties'].get('design_kind') == 'refuge' and 'terraces' in f['properties']['type']]
    hubs = sorted(hubs, key=lambda f: f['id'])
    housing_sites = shapely.union_all([metric(shape(f['geometry'])) for f in previous
                                      if f['properties']['effect_class'] == 'house'])
    open_station_space = city.buffer(-56).difference(housing_sites.buffer(56))
    spaces = []
    stop_refuges = {}

    def add(ident, kind, title, footprint, scene, rationale, steps, hazards, **design):
        clipped = shapely.union_all(parts(footprint.intersection(city)))
        if clipped.is_empty:
            raise ValueError(f'Design footprint outside the official commune: {ident}')
        rendered = []
        for part in scene:
            geom = shapely.union_all(parts(part['geometry'].intersection(city)))
            if not geom.is_empty:
                rendered.append({**part, 'geometry': mapping(lonlat(geom))})
        if not rendered:
            raise ValueError(f'No visible design geometry: {ident}')
        spaces.append(feature(ident, lonlat(clipped), {
            'intervention_id': ident, 'round': ROUND, 'effect_class': 'none', 'scored': False,
            'type': title, 'design_kind': kind, 'idea_source': 'planner', 'addresses': hazards,
            'answers_findings': ['transit_refuge'], 'rationale': rationale, 'design_steps': steps,
            'design_inputs': design, 'structures': rendered,
        }))

    for i, home in enumerate(housing, 1):
        p = home['properties']
        zone = shape(home['geometry'])
        site = metric(zone)
        scene = housing_scene(zone, p['built_m2'], p['height_m'], i)
        add(f'r4-terrace-{i:02}', 'terrace_architecture', f'Terrace {i:02} gardens and stepped homes', site, scene,
            'Stepped buildings rise above the planted terraces in the atlas design.',
            ['Give the new homes planted roof decks, sheltered galleries and shared gardens',
             'Link separated terraces with elevated public walkways where the spans suit the concept',
             'Use the accepted housing allocation and score for the full district'],
            ['hot_days', 'quake_pga'], housing_id=home['id'], massing='visual design', graded_height_m=p['height_m'])

        center = site.representative_point()
        access = [f for f in previous if f['properties'].get('design_inputs', {}).get('housing_id') == home['id']
                  and f['properties']['design_inputs'].get('mode') == 'bus']
        if len(access) != 1:
            raise ValueError(f'Missing Round 3 bus tie-in for {home["id"]}')
        road = metric(shape(access[0]['geometry']))
        outside = road.difference(site.buffer(8))
        stop = nearest_points(center, outside)[1] if not outside.is_empty else center
        direction = road.centroid
        angle = axis_angle(stop, direction)
        hub = min(hubs, key=lambda f: center.distance(metric(shape(f['geometry']).representative_point())))
        hub_name = hub['properties']['type'].replace(' clean-air and emergency center', '')
        ref = 'r4-interchange-' + hub_name.replace(' ', '-')
        ident = f'r4-feeder-stop-{i:02}'
        stop_scene = platforms(stop, angle)
        route = LineString([stop, direction])
        stop_scene.append(volume(strip(route, 2.5), .27, WAYFINDING))
        add(ident, 'feeder_stop', f'Terrace {i:02} feeder stops', rectangle(stop, 30, 33, angle).union(strip(route, 4)),
            stop_scene, 'A pair of shaded feeder platforms links the new homes with the terrace network.',
            ['Provide a bench, waste bin and recycling bin in each direction',
             'Mark step-free boarding and keep the clear lane outside the furniture zone',
             f'Direct passengers to the shared {hub_name} refuge or the designated accessible alternative'],
            ['wildfire', 'hot_days'], housing_id=home['id'], primary_refuge=ref, bus_link_id=access[0]['id'],
            signed_step_free_route=True, platforms=2, accessible_refuge_minutes_target=5)
        stop_refuges[ident] = ref

    for hub in hubs:
        original_anchor = metric(shape(hub['geometry']).representative_point())
        center = nearest_points(original_anchor, open_station_space)[1]
        hub_name = hub['properties']['type'].replace(' clean-air and emergency center', '')
        ident = 'r4-interchange-' + hub_name.replace(' ', '-')
        scene = platforms(translate(center, -26, 0), 90)
        scene.extend(convertible_room(center))
        connector = strip([center, original_anchor], 3)
        scene.append(volume(connector, .29, WAYFINDING))
        add(ident, 'convertible_interchange', hub_name.title() + ' interchange and clean-air bay',
            rectangle(center, 78, 52, dx=-12).union(connector), scene,
            'An open station pavilion can become a short-stay cleaner-air bay while its public boarding path stays open.',
            ['Keep benches, waste and recycling on both platforms and a separate wheelchair-clear boarding path',
             'Close transparent panels around the waiting bay and start battery-backed filtration and cooling',
             'Keep step-free egress operable from inside during a blackout and provide staffed assistance',
             'Share critical power with the adjacent islandable refuge microgrid'],
            ['wildfire', 'hot_days', 'quake_pga'], platforms=2, shared_refuge=hub['id'],
            accessible_refuge_minutes_target=5, clinical_autonomy_hours_target=96)

    for ident, name, location, angle in LOWER_STATIONS:
        center = metric(Point(location))
        scene = platforms(translate(center, -25, -27), angle)
        scene.extend(waterfront_refuge(center, angle))
        add(f'r4-waterfront-{ident}', 'waterfront_interchange', f'{name} station and raised refuge',
            rectangle(center, 114, 96, angle), scene,
            'The station serves an elevated public garden terrace with an earthquake- and tsunami-resistant refuge design.',
            ['Keep waterfront platforms open with benches and separate waste and recycling bins',
             'Use illuminated directions to the protected terrace and a mapped alternate area of safety',
             'Integrate the step-free approach into the public promenade and test the complete ascent and queuing time',
             'Keep movable coastal flood controls clear of evacuation approaches'],
            ['flood_coast', 'quake_pga'], platforms=2, accessible_refuge_minutes_target=5,
            official_plan='https://bibliogrd.senapred.gob.cl/handle/1671/9094',
            refuge_elevation='illustrative deck; local inundation height and margin require design')
        if ident in ('torpederas', 'portales'):
            # The low slot on the wet edge remains separate from the access path.
            control = rectangle(center, 51, 5, angle, dy=38)
            add(f'r4-flood-gate-{ident}', 'flood_gate', f'{name} retractable flood protection', control,
                [volume(control, .45, INK), volume(rectangle(center, 46, .7, angle, dy=38), .72, WALK, .45)],
                'The normally flush barrier protects the seaward edge during storm flooding and preserves the daily waterfront view.',
                ['Use a self-closing wet-edge barrier where suitable',
                 'Keep the public ramps and evacuation approaches on the independent landside route',
                 'Design the refuge for tsunami and seismic loads independently of the movable barrier'],
                ['flood_coast'], activation='storm flood design', default_position='stowed')

    breakwater = next(f for f in previous if f['id'] == 'r3-harbor-wave')
    g = metric(shape(breakwater['geometry']))
    axis = corridor_axis(g)
    machines = []
    for fraction in (.18, .38, .58, .78):
        pos = axis.interpolate(fraction, normalized=True)
        machines.extend([volume(rectangle(pos, 14, 9), 3.4, INK),
                         volume(rectangle(pos, 10, 7), 4.6, SOLAR, 3.4)])
    add('r4-harbor-energy', 'marine_energy', 'Molo de Abrigo marine energy chambers', g, machines,
        'Wave-energy chambers form part of the working breakwater. Designated turbine berths allow evaluation of ebb and flood currents.',
        ['Keep all channels for shipping, swimmers and artisanal fishing open',
         'Locate tidal units where tidal current measurements support them',
         'Keep emergency refuge power on local solar and storage'],
        ['flood_coast'], wave_output='design study', tidal_output='site resource unverified')

    for f in previous:
        p = f['properties']
        if p.get('design_kind') != 'cableway':
            continue
        g = metric(shape(f['geometry']))
        axis = corridor_axis(g)
        scene = []
        for stop in (axis.interpolate(.04, normalized=True), axis.interpolate(.96, normalized=True)):
            scene.extend([
                volume(rectangle(stop, 24, 19), 6, IVORY),
                volume(rectangle(stop, 28, 23), 7, INK, 6),
                volume(rectangle(stop, 21, 16), 7.5, SOLAR, 7),
            ])
        scene.append(volume(strip(axis, 1.8), 19.5, INK, 18.8))
        for fraction in (.25, .5, .75):
            node = axis.interpolate(fraction, normalized=True)
            scene.append(volume(rectangle(node, 2.6, 2.6), 19, INK))
            scene.append(volume(rectangle(translate(node, 3, 0), 5, 3), 17.7, TERRACOTTA, 14.5))
        add(f['id'].replace('r3-', 'r4-') + '-stations', 'cable_station', p['type'] + ' stations and cabins',
            g.buffer(16, quad_segs=2), scene,
            'Solar-roofed terminals join the everyday hillside trips to the surface network.',
            ['Provide a step-free link between road transit and the cable terminal',
             'Keep the independent bus and walking routes available when the cableway closes'],
            ['quake_pga', 'wildfire'], route_id=f['id'])

    if len(stop_refuges) != 19 or len(hubs) != 4:
        raise ValueError('Round 4 requires the approved terrace hubs and housing layout')
    by_id = {f['id']: f for f in spaces}
    for ident, primary in stop_refuges.items():
        if primary not in by_id:
            raise ValueError(f'Unknown primary refuge for {ident}')
    return spaces


def axis_angle(a, b):
    import math
    return math.degrees(math.atan2(b.y - a.y, b.x - a.x)) if a.distance(b) > 0.1 else 0


def corridor_axis(geometry):
    # Follow the dominant direction of the published corridor for the diagrammatic cable.
    hull = list(geometry.minimum_rotated_rectangle.exterior.coords)[:4]
    edges = [(Point(hull[i]), Point(hull[(i + 1) % 4])) for i in range(4)]
    short = sorted(edges, key=lambda ab: ab[0].distance(ab[1]))[:2]
    ends = [LineString(edge).interpolate(.5, normalized=True) for edge in short]
    return LineString(ends)


def platforms(center, angle):
    scene = []
    for offset in (-10, 10):
        scene.append(volume(rectangle(center, 24, 7, angle, dy=offset), .35, IVORY))
        scene.append(volume(rectangle(center, 16, 5, angle, dy=offset), 3.5, SOLAR, 3.05))
        for dx in (-6.5, 6.5):
            scene.append(volume(rectangle(center, .75, .75, angle, dx=dx, dy=offset - 1.75), 3.1, INK))
        scene.append(volume(rectangle(center, 5.5, .75, angle, dx=-2, dy=offset - 1.4), .83, TERRACOTTA, .35))
        scene.append(volume(rectangle(center, 1, 1, angle, dx=6, dy=offset - 1.4), 1.25, INK, .35))
        scene.append(volume(rectangle(center, 1, 1, angle, dx=7.2, dy=offset - 1.4), 1.25, GREEN, .35))
        scene.append(volume(rectangle(center, 21, .42, angle, dy=offset + 2.75), .4, WALK, .35))
    return scene


def convertible_room(center):
    scene = [
        volume(rectangle(center, 27, 19), .5, IVORY),
        volume(rectangle(center, 29, 21), 5.7, INK, 5),
        volume(rectangle(center, 26, 18), 6.2, GREEN, 5.7),
        volume(rectangle(center, 22, 7, dy=4), 6.8, SOLAR, 6.2),
    ]
    for x in (-11, 11):
        for y in (-7, 7):
            scene.append(volume(rectangle(center, .9, .9, dx=x, dy=y), 5, INK, .5))
    for x in (-7, 7):
        scene.append(volume(rectangle(center, 4.5, .8, dx=x, dy=-5), 1, TERRACOTTA, .5))
    for y in (-8, 8):
        # Two entries remain legible in modelled shelter mode.
        for x in (-7.1, 7.1):
            scene.append(volume(rectangle(center, 10, .45, dx=x, dy=y), 4.95, GLAZING, .5,
                                glazed=True, mode='shelter'))
    for x in (-12.2, 12.2):
        scene.append(volume(rectangle(center, .45, 15.8, dx=x), 4.95, GLAZING, .5, glazed=True, mode='shelter'))
        scene.append(volume(rectangle(center, 1.2, 2.8, dx=x), 4.95, GLAZING, .5, glazed=True, mode='daily'))
    scene.extend([
        volume(rectangle(center, 3, 2.5, dx=8, dy=5), 2, GREEN, .5),
        volume(rectangle(center, 7, .35, dy=-10.8), 3.35, LEAF, 3.05, mode='daily'),
        volume(rectangle(center, 7, .35, dy=-10.8), 3.35, WALK, 3.05, mode='shelter'),
    ])
    return scene


def waterfront_refuge(center, angle):
    scene = [
        volume(rectangle(center, 58, 37, angle), 12.8, IVORY, 11.3),
        volume(rectangle(center, 54, 32, angle), 13, WALK, 12.8),
        volume(rectangle(center, 22, 16, angle, dx=-11), 13.7, GREEN, 13),
        volume(rectangle(center, 20, 12, angle, dx=11), 18.4, SOLAR, 17.6),
        # Visible approach easements and public terraces carry the evacuation alignment.
        volume(rectangle(center, 67, 8, angle, dy=-25), .35, WALK),
        volume(rectangle(center, 8, 33, angle, dx=30, dy=-12), .35, WALK),
    ]
    for dx in (-22, 0, 22):
        for dy in (-12, 12):
            scene.append(volume(rectangle(center, 2.8, 2.8, angle, dx=dx, dy=dy), 11.5, INK))
    for dx in (4, 18):
        for dy in (-4, 4):
            scene.append(volume(rectangle(center, .8, .8, angle, dx=dx, dy=dy), 17.6, INK, 13))
    return scene


def housing_scene(zone, footprint, base_height, variant):
    blocks = [metric(g) for g in slabs(zone, footprint)]
    candidates = sorted(blocks, key=lambda g: -g.area)[:3]
    scene = []
    decks = []
    for j, slab in enumerate(candidates):
        point = slab.representative_point()
        x1, y1, x2, y2 = slab.bounds
        width = min(26, max(10, (x2 - x1) * .83))
        length = min(54, max(14, (y2 - y1) * .72))
        podium = rectangle(point, width, length).intersection(slab)
        if podium.area < 10:
            continue
        top = base_height + 15 + 6 * ((variant + 2 * j) % 6)
        upper = rectangle(point, width * .78, length * .72).intersection(podium)
        crown = rectangle(point, width * .65, length * .55).intersection(upper)
        scene.extend([
            volume(podium, base_height + 5, TERRACOTTA, base_height),
            volume(podium, base_height + 5.65, GREEN, base_height + 5),
            volume(upper, top - 5, IVORY, base_height + 5.65),
            volume(upper, top - 4.2, GREEN, top - 5),
            volume(crown, top, GLAZING if j % 2 else TERRACOTTA, top - 4.2),
            volume(crown, top + .8, LEAF, top),
        ])
        decks.append(point)
        if crown.area > 20:
            panel = rectangle(point, width * .4, length * .23).intersection(crown)
            scene.append(volume(panel, top + 1.6, SOLAR, top + .8))
    decks.sort(key=lambda p: p.x)
    for a, b in zip(decks, decks[1:]):
        if 5 < a.distance(b) < 85:
            bridge = strip([a, b], 4).intersection(metric(zone))
            scene.append(volume(bridge, base_height + 5.5, WALK, base_height + 4.2))
    if not scene:
        raise ValueError('Housing block has no area for an architectural study')
    return scene


async def publish(analysis_id, replace_head=None):
    shared = Store()
    saved = UTOPIAS / SLUG
    client = PangeAI(mode='relay', channel='transit-refuge-round')
    with shared.lease():
        old = load(saved / 'state.json')
        head = old['rounds'][old['head'] - 1]
        if head['state_ref'] == PARENT_REF:
            prior = head
        elif replace_head and head['state_ref'] == replace_head and head.get('parent_ref') == PARENT_REF:
            prior = old['rounds'][ROUND - 2]
        else:
            raise ValueError('The approved starting state changed')
        active = [f for f in load(saved / 'interventions.geojson')['features'] if f['properties']['round'] < ROUND]
        official = metric(boundary()).buffer(-2)
        new = interventions(active, official)
        ledger, locks = grade(new, {}, {'reply': REPLY, 'accepted_risks': []},
                              REQUEST, prior['ledger'], ROUND, existing=active)
        keys = [k for k in prior['ledger'] if not k.startswith('delta.')]
        if any(ledger[k]['value'] != prior['ledger'][k]['value'] for k in keys):
            raise ValueError('The design-only round changed a graded quantity')
        print(f'Publishing {len(new)} design interventions and their parent state', flush=True)
        ref, saves, echoes = await publish_state(client, new, PARENT_REF, len(active))
        record = {'round': ROUND, 'state_ref': ref, 'parent_ref': PARENT_REF,
                  'save_call_ids': saves, 'echo_call_ids': echoes, 'feature_count': len(active) + len(new),
                  'request': REQUEST, 'ledger': ledger, 'analysis_ids': [analysis_id], 'status': 'accepted'}
        state = {'head': ROUND, 'rounds': old['rounds'][:ROUND - 1] + [record]}
        scratch = Store(draft=ROOT / 'log/utopia-work/transit-refuge/_draft')
        with scratch.staging() as staging:
            shutil.copytree(saved / 'rounds', staging / 'rounds')
            rd = staging / 'rounds' / str(ROUND)
            write(rd / 'request.json', REQUEST)
            write(rd / 'feedback.json', {'based_on_round': 3, 'findings': [{
                'id': 'transit_refuge', 'kind': 'design_review', 'source': 'analyst', 'issue': None,
                'analysis_id': analysis_id, 'block_ids': [], 'hexes': [], 'place_names': [], 'metrics': {},
                'text': 'PangeAI review of station conversion, universal access and shared refuge design.',
            }]})
            write(rd / 'reasoning.json', {'author': 'User-led Valparaíso design', 'reply': REPLY,
                    'locks': locks, 'attempts': [{'violations': []}], 'accepted_risks': [],
                    'receipts': {'state_ref': ref, 'save_call_ids': saves, 'echo_call_ids': echoes},
                    'interventions': [{k: v for k, v in f['properties'].items() if k != 'structures'} for f in new]})
            rebuild(staging, state, active + new, ledger, load(saved / 'issues.json'), load(saved / 'numbers.json'))
            scratch.validate(staging)
            scratch.replace(staging, scratch.draft)
        result = scratch.save('Valparaíso 2100 — Current best', SLUG, version='2026-12-02b',
                              model='toolkit-screened', replace_existing=True)
        if shared.state() == old:
            shared.load_named(SLUG)
        print(result, flush=True)


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--analysis-id', required=True)
    args.add_argument('--replace-head', help='Update this exact Round 4 ref while keeping its accepted Round 3 parent')
    options = args.parse_args()
    asyncio.run(publish(options.analysis_id, options.replace_head))
