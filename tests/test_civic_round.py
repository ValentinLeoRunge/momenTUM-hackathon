from collections import Counter

import shapely
from shapely.geometry import shape

from backend.files import UTOPIAS, load
from backend.geoio import metric
from backend.geometry import validate_city_features
from scripts.build_civic_round import assemble, choose_sites


def test_civic_round_has_real_city_sites_and_separate_protected_space():
    active = [f for f in load(UTOPIAS / 'current-best/interventions.geojson')['features'] if f['properties']['round'] < 6]
    sites = choose_sites(active)
    new = assemble(active, sites)
    validate_city_features(new)
    counts = Counter(f['properties']['design_kind'] for f in new)
    assert counts == {'civic_commons': 4, 'civic_connection': 4, 'civic_lifeline': 4, 'ravine_care': 11}
    commons_by_id = {f['id']: f for f in new if f['properties']['design_kind'] == 'civic_commons'}
    distinctive_roles = {
        'western-terraces': 'family_market_courtyard',
        'northeastern-terraces': 'homework_garden',
        'central-terraces': 'quiet_care_garden',
        'southern-terraces': 'commuter_waiting_court',
    }
    for suffix, role in distinctive_roles.items():
        commons = commons_by_id['r6-commons-' + suffix]
        roles = {s['role'] for s in commons['properties']['structures']}
        assert role in roles
        assert not (set(distinctive_roles.values()) - {role}) & roles
        assert {'accessible_restrooms', 'accessible_play', 'shared_table', 'replacement_bus_waiting'} <= roles
    west_roles = {s['role'] for s in commons_by_id['r6-commons-western-terraces']['properties']['structures']}
    assert not {'local_food_kiosk', 'local_vendor_kiosk', 'multiuse_court', 'library_workshop_clinic'} & west_roles
    for yard in [f for f in new if f['properties']['design_kind'] == 'civic_lifeline']:
        inputs = yard['properties']['design_inputs']
        assert inputs['intended_local_loads']
        assert 'clinical_autonomy_hours_target' not in inputs
        assert 'Existing refuge microgrid' in inputs['protected_refuge_power']
    housing_and_market = shapely.union_all([metric(shape(f['geometry'])) for f in active
        if f['properties']['effect_class'] == 'house' or f['properties'].get('design_kind') == 'terrace_market'])
    for commons in [f for f in new if f['properties']['design_kind'] == 'civic_commons']:
        assert not metric(shape(commons['geometry'])).intersects(housing_and_market)
        objects = commons['properties']['structures']
        aisle = next(shape(p['geometry']) for p in objects if p['role'] == 'protected_civic_aisle')
        for obj in objects:
            if obj['role'] in ('commons_deck', 'protected_civic_aisle'):
                continue
            assert metric(shape(obj['geometry']).intersection(aisle)).area < .001
        play = next(shape(p['geometry']) for p in objects if p['role'] == 'accessible_play')
        reserve = next(f for f in new if f['id'] == commons['id'].replace('commons', 'lifeline'))
        assert metric(shape(reserve['geometry']).intersection(play)).area < .001
    for link in [f for f in new if f['properties']['design_kind'] == 'civic_connection']:
        path = metric(shape(link['geometry']))
        assert not path.intersects(housing_and_market)
        station = next(f for f in active if f['id'] == link['properties']['design_inputs']['primary_refuge'])
        for platform in station['properties']['structures']:
            if platform['top_m'] == .35:
                assert path.intersection(metric(shape(platform['geometry']))).area < .001
