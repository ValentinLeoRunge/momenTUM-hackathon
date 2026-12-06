"""Revise the accepted city to the user's fixed displayed boundary, with a new receipt chain."""
import argparse
import asyncio
from copy import deepcopy
import math
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import shapely
from shapely.affinity import translate
from shapely.geometry import LineString, mapping, shape
from shapely.ops import nearest_points

from backend.files import ROOT, UTOPIAS, load, write
from backend.geoio import boundary, extent, metric, lonlat
from backend.geometry import parts, validate_city_features
from backend.ledger import factor
from backend.pangeai import PangeAI
from backend.rounds import grade, publish_state, rebuild
from backend.store import Store
from scripts.build_transit_refuge_round import corridor_axis, rectangle, strip, volume, IVORY, INK, SOLAR, TERRACOTTA

SAVED = UTOPIAS / 'current-best'
WORK = ROOT / 'log/utopia-work/displayed-boundary'
SOURCE = 'a1c500ffe3a83fb4'


def longest_line(g):
    if g.geom_type == 'LineString':
        return g
    lines = [x for x in getattr(g, 'geoms', []) if x.geom_type == 'LineString']
    if not lines:
        raise ValueError('No continuous interior cable alignment')
    return max(lines, key=lambda x: x.length)


def revise(features):
    allowed = shapely.make_valid(metric(boundary().intersection(extent()))).buffer(-3)
    houses = shapely.union_all([metric(shape(f['geometry'])) for f in features if f['properties']['effect_class'] == 'house'])
    keep, actions, axes = [], [], {}
    for original in features:
        f = deepcopy(original)
        p = f['properties']; ident = f['id']; g = shapely.make_valid(metric(shape(f['geometry'])))
        outside = not extent().covers(shape(f['geometry'])) or any(not extent().covers(shape(s['geometry'])) for s in p.get('structures', []))
        if not outside:
            keep.append(f)
            continue
        if p['effect_class'] != 'none':
            raise ValueError('Scored geometry must not be changed by this repair')
        inside = g.intersection(allowed)
        if inside.is_empty or inside.area < 10 or p.get('design_kind') == 'flood_gate':
            actions.append({'id': ident, 'action': 'remove', 'reason': 'Required site lies outside fixed shown boundary; partial flood controls are not retained'})
            continue
        action = 'retain_connected_interior_segment'
        if ident in ('r3-cable-3', 'r4-cable-3-stations', 'r4-cable-4-stations'):
            route_id = p.get('design_inputs', {}).get('route_id', ident)
            if route_id not in axes:
                source = next(x for x in features if x['id'] == route_id)
                axes[route_id] = longest_line(corridor_axis(metric(shape(source['geometry']))).intersection(allowed.buffer(-40)))
            axis = axes[route_id]
            if axis.length < 100:
                raise ValueError('Interior cable route is too short')
            if ident.startswith('r3-'):
                inside = strip(axis, 16)
                p['type'] = 'Interior hillside cableway segment'
            else:
                scene = []
                for node in (axis.interpolate(.04, normalized=True), axis.interpolate(.96, normalized=True)):
                    scene.extend([volume(rectangle(node, 24, 19), 6, IVORY),
                                  volume(rectangle(node, 28, 23), 7, INK, 6),
                                  volume(rectangle(node, 21, 16), 7.5, SOLAR, 7)])
                scene.append(volume(strip(axis, 1.8), 19.5, INK, 18.8))
                for frac in (.25, .5, .75):
                    node = axis.interpolate(frac, normalized=True)
                    scene.append(volume(rectangle(node, 2.6, 2.6), 19, INK))
                    scene.append(volume(rectangle(translate(node, 3, 0), 5, 3), 17.7, TERRACOTTA, 14.5))
                inside = shapely.union_all([strip(axis, 32)] + [s['geometry'] for s in scene])
                p['structures'] = [{**s, 'geometry': mapping(lonlat(s['geometry']))} for s in scene]
                p['type'] = 'Interior hillside cable terminals and cabins'
            action = 'rebuild_interior_cable_endpoints'
        elif ident == 'r4-waterfront-portales':
            # Move the complete station/deck as one object; do not truncate its platforms or stairs.
            assembly = shapely.union_all([g] + [metric(shape(s['geometry'])) for s in p['structures']])
            center = assembly.centroid
            radius = max(math.hypot(x - center.x, y - center.y) for part in parts(assembly) for x, y in part.exterior.coords)
            safe = allowed.buffer(-radius - 3).difference(houses.buffer(radius + 10))
            target = nearest_points(center, safe)[1]
            dx, dy = target.x - center.x, target.y - center.y
            inside = translate(g, dx, dy)
            for s in p['structures']:
                s['geometry'] = mapping(lonlat(translate(metric(shape(s['geometry'])), dx, dy)))
            p['type'] = 'Portales inland transfer and refuge concept'
            p['design_steps'] = ['Keep the complete raised deck, boarding areas and approach within the fixed design area',
                                 'Survey the relocated site and design step-free entry, foundation and appropriate hazard protection',
                                 'No connection or refuge coverage is claimed for the excluded waterfront']
            p['design_inputs'].pop('official_plan', None)
            p['design_inputs']['relocation_m'] = round(math.hypot(dx, dy), 1)
            action = 'relocate_complete_station_inland'
        else:
            pieces = parts(inside)
            if not pieces:
                raise ValueError(f'No usable interior part: {ident}')
            inside = max(pieces, key=lambda x: x.area)
            if p.get('structures'):
                raise ValueError(f'Explicit structure redesign missing: {ident}')
            if p.get('design_kind') == 'tsunami':
                p['type'] = p['type'].replace('accessible tsunami evacuation corridor', 'interior evacuation approach')
                p['design_steps'] = ['Reserve the continuous interior route segment within the shown city boundary',
                                     'Survey grades, crossing conflicts and the complete route to a suitable interior refuge',
                                     'The excluded coastal connection and complete tsunami evacuation coverage are not provided']
            elif p.get('design_kind') == 'living_coast':
                p['type'] = 'Portales interior public garden'
                p['design_steps'] = ['Keep this public garden inside the fixed design boundary',
                                     'Survey vegetation and circulation; no beach access or coastal protection is claimed']
                p['design_inputs'] = {}
            elif p.get('design_kind') == 'heat_recovery':
                p['type'] = 'Interior heat-recovery network reservation'
                p['design_inputs'] = {'heat_source_and_demand': 'Unverified after boundary restriction'}
            elif p.get('design_kind') == 'rapid_bus':
                p['type'] = 'Interior rapid-bus corridor segment'
        f['geometry'] = mapping(lonlat(inside))
        p['boundary_revision'] = {'source_state': SOURCE, 'action': action,
                                  'reason': 'Max requires the existing shown outline to remain fixed',
                                  'outside_connection_status': 'Excluded; no complete external service or hazard coverage claimed'}
        p['rationale'] = 'Redesigned within the fixed shown city boundary. ' + (
            'The complete Portales station is relocated inland; suitable protection and accessible entry require site-specific design.'
            if action == 'relocate_complete_station_inland' else
            'Only the retained interior service or public-space segment is proposed; excluded coastal destinations are outside this design.')
        validate_city_features([f])
        keep.append(f)
        actions.append({'id': ident, 'action': action, 'type': p['type'], 'remaining_m2': round(inside.area, 2)})
    validate_city_features(keep)
    ids = {f['id'] for f in keep}
    for f in keep:
        for key in ('primary_refuge', 'shared_refuge', 'route_id'):
            ref = f['properties'].get('design_inputs', {}).get(key)
            if ref and ref not in ids:
                raise ValueError(f'Dangling {key}: {f["id"]} -> {ref}')
    return keep, actions


def recorded_measurements(record):
    """Rehydrate unchanged scored measurements from the existing verified grade receipts."""
    data = {}
    for rid in record.get('grade_call_ids', []):
        doc = load(ROOT / 'log/responses' / (rid + '.json'))
        for i, site in enumerate(doc['payload']['sites']):
            row = data.setdefault(site['id'], {'hazards': {}, 'receipts': [], 'outside': False})
            row['receipts'].append(rid)
            row['outside'] |= site['outside_boundary'] is not False
            def val(raw, path):
                return factor(raw, rid, f'payload.sites.{i}.' + path, record['round']) if type(raw) in (int, float) and math.isfinite(raw) else None
            if 'area' not in row:
                row['area'] = val(site.get('area_m2'), 'area_m2')
            for k in ('population', 'built_surface', 'greenness', 'solar_pvout', 'wind_speed_100m'):
                v = val((site.get('values', {}).get(k) or {}).get('mean'), f'values.{k}.mean')
                if v: row[k] = v
            cover = (site.get('values', {}).get('land_cover') or {}).get('shares')
            if cover: row['cover'] = cover
            for h, e in site.get('exposure', {}).items():
                if e.get('modelled'):
                    row['hazards'].setdefault(h, {k: val(e.get(raw), f'exposure.{h}.{raw}') for k, raw in
                        [('people', 'residents_in_zone'), ('built', 'built_m2_in_zone'), ('share', 'zone_share')]})
    return data


async def run(publish=False):
    old = load(SAVED / 'state.json')
    if old['rounds'][-1]['state_ref'] != SOURCE:
        raise ValueError('Starting city changed; use the preserved source snapshot for a new revision')
    original = load(SAVED / 'interventions.geojson')['features']
    revised, actions = revise(original)
    WORK.mkdir(parents=True, exist_ok=True)
    report = {'source_state': SOURCE, 'boundary': 'baseline/extent.geojson', 'actions': actions,
              'original_count': len(original), 'revised_count': len(revised)}
    write(WORK / 'proposal.geojson', {'type': 'FeatureCollection', 'features': revised})
    write(WORK / 'report.json', report)
    print(report, flush=True)
    if not publish:
        return
    archive = WORK / ('prior-' + SOURCE)
    if not archive.exists():
        shutil.copytree(SAVED, archive)
    shared = Store(); client = PangeAI(mode='relay', channel='displayed-boundary')
    with shared.lease(), shared.staging() as stage:
        if load(SAVED / 'state.json') != old:
            raise ValueError('City changed during boundary review')
        shutil.copytree(SAVED, stage, dirs_exist_ok=True)
        records = deepcopy(old['rounds'][:2]); active = [f for f in revised if f['properties']['round'] <= 2]
        parent = records[-1]['state_ref']
        for number in range(3, old['head'] + 1):
            old_record = old['rounds'][number - 1]
            new = [f for f in revised if f['properties']['round'] == number]
            reason = load(SAVED / 'rounds' / str(number) / 'reasoning.json')
            ledger, locks = grade(new, recorded_measurements(old_record), reason, old_record['request'], records[-1]['ledger'], number, existing=active)
            if {k: v['value'] for k, v in ledger.items()} != {k: v['value'] for k, v in old_record['ledger'].items()}:
                raise ValueError('Boundary repair changed a scored ledger value')
            ref, saves, echoes = await publish_state(client, new, parent, len(active))
            record = {**old_record, 'parent_ref': parent, 'state_ref': ref, 'save_call_ids': saves,
                      'echo_call_ids': echoes, 'feature_count': len(active) + len(new), 'ledger': ledger}
            records.append(record); active += new; parent = ref
            reason['interventions'] = [{k: v for k, v in f['properties'].items() if k != 'structures'} for f in new]
            reason['locks'] = locks
            reason['boundary_revision'] = {'source_state': SOURCE, 'actions': [x for x in actions if x['id'].startswith(f'r{number}-')]}
            reason['receipts'] = {**reason.get('receipts', {}), 'state_ref': ref, 'save_call_ids': saves, 'echo_call_ids': echoes}
            if number in (3, 4):
                reason['reply']['headline'] = 'Interior city design within the fixed shown boundary'
                reason['reply']['explanation'] = 'Keep the accepted housing and inland services. Remove excluded coastal proposals, retain continuous interior route segments and rebuild affected cable endpoints. Relocate the complete Portales station inside the design area.'
                reason['reply']['limits'] = 'No complete service to excluded coastal destinations is claimed. Interior access, capacity and hazard performance require validation.'
            write(stage / 'rounds' / str(number) / 'reasoning.json', reason)
            print({'round': number, 'ref': ref, 'count': len(active)}, flush=True)
        state = {'head': old['head'], 'rounds': records}
        rebuild(stage, state, active, records[-1]['ledger'], load(SAVED / 'issues.json'), load(SAVED / 'numbers.json'))
        shared.validate(stage)
        markers = load(stage / 'markers.geojson')['features']
        if any(not extent().covers(shape(f['geometry'])) for f in markers):
            raise ValueError('A map marker leaves the shown city boundary')
        meta = load(SAVED / 'meta.json'); meta['head_state_ref'] = parent
        write(stage / 'meta.json', meta)
        shared.validate_saved(stage, 'current-best')
        shared.replace(stage, SAVED)
        write(UTOPIAS / 'index.json', shared.index())
        if shared.state() == old:
            shared.load_named('current-best')
        report['state_ref'] = parent
        write(ROOT / 'docs/qa/displayed-boundary-revision.json', report)
        print({'complete': True, 'state_ref': parent, 'features': len(active)}, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish', action='store_true')
    asyncio.run(run(parser.parse_args().publish))
