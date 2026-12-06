"""Reconstruct current hazard evidence from the accepted city's saved receipts."""
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.files import BASE, ROOT, RESPONSES, UTOPIAS, load, write
from backend.ledger import baseline, grade_snapshot, verify_ledger
from backend.store import Store
from scripts.fix_displayed_boundary import recorded_measurements


def build():
    city = UTOPIAS / 'current-best'
    state = Store().validate(city)
    features = load(city / 'interventions.geojson')['features']
    numbers = load(BASE / 'numbers.json')
    receipt = numbers['city.residents_2025']['call_id']
    payload = load(RESPONSES / f'{receipt}.json')['payload']
    for index, hazard in enumerate(payload['hazards']):
        numbers[f"hazard.{hazard['layer']}.built_m2_in_zone"] = {
            'value': hazard['built_m2_in_zone'],
            'unit': 'm²',
            'call_id': receipt,
            'source': f'check_city: payload.hazards.{index}.built_m2_in_zone',
        }
    original = baseline(numbers)
    current = original
    housing_sites = []
    for record in state['rounds'][:state['head']]:
        number = record['round']
        changes = [f for f in features if f['properties']['round'] == number]
        measured = recorded_measurements(record)
        for change in changes:
            kind = change['properties']['effect_class']
            if kind not in ('house', 'relocate_out'):
                continue
            if kind == 'house':
                site = measured[change['id']]
                housing_sites.append({'id': change['id'], 'area_m2': site['area'],
                                      'greenness_ndvi': site.get('greenness'),
                                      'existing_built_surface_m2': site.get('built_surface')})
            for hazard in payload['hazards']:
                field = 'share' if kind == 'house' else 'built'
                reading = measured[change['id']]['hazards'][hazard['layer']][field]
                if reading is None:
                    raise ValueError(f"Missing {field} reading for {change['id']} / {hazard['layer']}")
        current = grade_snapshot(current, changes, measured, number)

    logged = {row['call_id'] for line in (ROOT / 'log/calls.jsonl').read_text().splitlines()
              if (row := json.loads(line)).get('call_id') and not row.get('pending')}
    verify_ledger(original, features, logged=logged)
    verify_ledger(current, features, logged=logged)
    active = load(city / 'ledger.json')
    if any(current[key]['value'] != value['value'] for key, value in active.items()):
        raise ValueError('Reconstruction differs from the active ledger')
    keys = [key for key in original if key.endswith(('.residents_in_zone', '.built_m2_in_zone'))]
    area = math.fsum(site['area_m2']['value'] for site in housing_sites)
    ndvi_sites = [site for site in housing_sites if site['greenness_ndvi'] is not None]
    ndvi_area = math.fsum(site['area_m2']['value'] for site in ndvi_sites)
    return {
        'intervention_state_ref': state['rounds'][state['head'] - 1]['state_ref'],
        'baseline_boundary_ref': numbers['city.boundary_ref']['value'],
        'method': 'Baseline minus toolkit exposure on cleared sites plus design population or footprint times measured zone share at receiving sites.',
        'hazards': {key: {'baseline': original[key], 'plan': current[key],
                          'change_from_baseline': current[key]['value'] - original[key]['value']}
                    for key in keys},
        'sustainability': {
            'baseline_receipt': receipt,
            'baseline_land_path': 'payload.land_today',
            'baseline_land': payload['land_today'],
            'scored_green_area_m2': active['green_area']['value'],
            'scored_energy_sites': [f['id'] for f in features if f['properties']['effect_class'] == 'energy_site'],
            'housing_sites': housing_sites,
            'housing_site_area_m2': area,
            'housing_site_ndvi_coverage_m2': ndvi_area,
            'housing_site_area_weighted_ndvi': (
                math.fsum(site['greenness_ndvi']['value'] * site['area_m2']['value'] for site in ndvi_sites)
                / ndvi_area if ndvi_area else None),
        },
    }


if __name__ == '__main__':
    write(ROOT / 'docs/qa/current-best-hazard-evidence.json', build())
