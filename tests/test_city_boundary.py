import asyncio

import pytest
from shapely.geometry import box, mapping

from backend.files import UTOPIAS, load
from backend.geometry import validate_city_features
from backend.geoio import extent, boundary
from backend.rounds import publish_state
from backend.rounds import grade
from backend.ledger import baseline, LockFailure


def design(footprint, structure=None):
    props = {'effect_class': 'none', 'scored': False}
    if structure is not None:
        props['structures'] = [{'geometry': mapping(structure)}]
    return {'id': 'public-space', 'type': 'Feature', 'geometry': mapping(footprint), 'properties': props}


def test_full_geometry_and_structures_must_fit_including_unscored_designs():
    city = box(0, 0, 10, 10)
    validate_city_features([design(box(1, 1, 9, 9), box(2, 2, 8, 8))], city)
    # The centre is inside; a whole-footprint check must still reject the overhang.
    with pytest.raises(ValueError, match='footprint leaves'):
        validate_city_features([design(box(1, 1, 11, 9))], city)
    with pytest.raises(ValueError, match='structure 0 leaves'):
        validate_city_features([design(box(1, 1, 9, 9), box(8, 8, 11, 9))], city)
    with pytest.raises(ValueError, match='footprint leaves'):
        validate_city_features([design(box(4, 4, 6, 6))], city.difference(box(3, 3, 7, 7)))


def test_publishing_checks_the_boundary_before_any_tool_call():
    class NoCalls:
        async def call(self, *args, **kwargs):
            pytest.fail('An outside-city design reached PangeAI publishing')
    with pytest.raises(ValueError, match='official Valparaíso boundary'):
        asyncio.run(publish_state(NoCalls(), [design(box(0, 0, 1, 1))], None, 0))


def test_current_city_and_all_architecture_are_inside():
    validate_city_features(load(UTOPIAS / 'current-best/interventions.geojson')['features'])
    from shapely.geometry import shape
    assert all(extent().covers(shape(f['geometry'])) for f in load(UTOPIAS / 'current-best/markers.geojson')['features'])
    assert all(extent().covers(shape(f['geometry'])) for f in load(UTOPIAS / 'current-best/removed.geojson')['features'])


def test_official_city_membership_does_not_allow_leaving_the_shown_boundary():
    # This Playa Ancha site is municipal land outside the fixed white outline.
    harbor = box(-71.63695, -33.03595, -71.63685, -33.03585)
    assert boundary().covers(harbor)
    assert not extent().covers(harbor)
    with pytest.raises(ValueError, match='footprint leaves the shown city boundary'):
        validate_city_features([design(harbor)])


def test_boundary_revision_removes_excluded_sites_and_keeps_connected_interior_routes():
    from scripts.fix_displayed_boundary import revise
    from shapely.geometry import shape
    harbor = design(box(-71.63695, -33.03595, -71.63685, -33.03585))
    harbor['id'] = 'excluded-harbor'
    route = design(box(-71.6283, -33.0523, -71.6094, -33.0392))
    route['id'] = 'partial-route'
    route['properties'].update(round=3, type='Interior corridor', design_kind='rapid_bus', design_steps=[])
    revised, actions = revise([harbor, route])
    assert [f['id'] for f in revised] == ['partial-route']
    assert shape(revised[0]['geometry']).geom_type == 'Polygon'
    assert extent().covers(shape(revised[0]['geometry']))
    assert {a['action'] for a in actions} == {'remove', 'retain_connected_interior_segment'}


def test_grading_rejects_unscored_geometry_outside_city():
    request = {'goal': 'quality', 'issue': None, 'text': 'Add public space',
               'constraints': {'max_relocated_share': None, 'keep_historic_core': False}}
    with pytest.raises(LockFailure, match='inside:.*official Valparaíso boundary'):
        grade([design(box(0, 0, 1, 1))], {}, {'accepted_risks': []}, request, baseline(), 1)
