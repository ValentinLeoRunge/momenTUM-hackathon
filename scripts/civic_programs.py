"""Distinct neighborhood programs within the four screened Round 6 commons."""
from scripts.build_transit_refuge_round import GREEN, INK, IVORY, LEAF, SOLAR, TERRACOTTA, WAYFINDING

PROFILES = {
    'western-terraces': {
        'identity': 'Market and family commons',
        'rationale': 'Support the existing Saturday market with family seating, shaded play and repair workshops, rather than building a competing market or stage.',
        'hall': 'repair_workshop', 'hall_color': '#CE795B',
        'steps': ['Use the family courtyard for free seating and market overflow outside the protected aisle',
                  'Offer repair and maker workshops; keep food trading and performances at the existing Saturday market'],
        'loads': ['workshop task lighting', 'accessible toilet pumps', 'communications', 'protected-route lighting'],
    },
    'northeastern-terraces': {
        'identity': 'Daily services and food commons',
        'rationale': 'Bring modest local-food stalls, a cooperative library-workshop and school/work support into one everyday neighborhood destination.',
        'hall': 'cooperative_library_workshop', 'hall_color': '#4A9D9C',
        'steps': ['Use the local-food row for daily neighborhood shopping, with shared tables nearby',
                  'Open library, homework and cooperative workshop space throughout the week'],
        'loads': ['library task lighting', 'food cold-storage allowance', 'accessible toilet pumps', 'communications', 'protected-route lighting'],
    },
    'central-terraces': {
        'identity': 'Care and learning commons',
        'rationale': 'Prioritize care rooms, quiet learning and shaded rest for older residents and families, with ordinary civic rooms clearly separate from the shared refuge.',
        'hall': 'community_care_rooms', 'hall_color': '#7990B5',
        'steps': ['Keep the quiet garden, frequent rest seats and care-room entrance easy to find',
                  'Use the separate reading pavilion and small play area for calm intergenerational activity'],
        'loads': ['care-room essential sockets', 'care task lighting', 'accessible toilet pumps', 'communications', 'protected-route lighting'],
    },
    'southern-terraces': {
        'identity': 'Commuter and mobility commons',
        'rationale': 'Make longer daily trips more comfortable with sheltered commuter waiting, toilets, cycle parking and a work lounge, while retaining a separate refuge aisle.',
        'hall': 'commuter_work_lounge', 'hall_color': '#D5A34C',
        'steps': ['Use the expanded sheltered court for everyday and replacement-bus waiting without occupying boarding space',
                  'Provide cycle parking, journey information and a work lounge for longer-distance commuters'],
        'loads': ['journey information', 'waiting-area lighting', 'accessible toilet pumps', 'communications', 'protected-route lighting'],
    },
}


def commons_scene(draw, profile):
    """Draw distinct programs with shared basics and a furniture-free southern aisle."""
    draw(0, 0, 84, 80, .25, IVORY, role='commons_deck')
    # The universal facilities remain in the same locations at all four screened sites.
    draw(0, -35, 82, 6, .35, WAYFINDING, .25, 'protected_civic_aisle')
    draw(5, 20, 7, 8, 3.6, IVORY, .25, 'accessible_restrooms')
    draw(24, -11, 21, 17, .4, '#D9BA76', .25, 'accessible_play')
    draw(24, -11, 22, 18, 4.5, '#D2B770', 4.15, 'play_shade')
    for x, y in ((16, -17), (32, -17), (16, -5), (32, -5)):
        draw(x, y, .6, .6, 4.2, INK, .4, 'shade_post')
    for x in (19, 27):
        draw(x, -11, 3, 3, 1.2, LEAF, .4, 'play_element')
    draw(-23, -25, 30, 10, .4, '#A4BFC3', .25, 'replacement_bus_waiting')
    draw(-23, -25, 28, 8, 3.8, SOLAR, 3.5, 'replacement_waiting_canopy')
    for x in (-32, -17):
        draw(x, -25, 6, .65, .85, TERRACOTTA, .6, 'waiting_bench')
    for x in (-11, -9):
        draw(x, -27, 1, 1, 1.3, GREEN if x == -11 else INK, .4, 'sorted_bin')
    for x in (-22, -6):
        draw(x, 13, 10, 1.8, 1.05, TERRACOTTA, .9, 'shared_table')
        for y in (10.8, 15.2):
            draw(x, y, 8, .6, .7, GREEN, .5, 'shared_bench')
    for x, y in ((-38, 17), (-36, -17), (4, -17), (0, 36), (36, 34)):
        draw(x, y, 4, 4, .9, GREEN, .25, 'rain_garden')
        draw(x, y, .4, .4, 3.2, TERRACOTTA, .9, 'tree_trunk')
        draw(x, y, 5, 5, 5, LEAF, 3.2, 'tree_canopy')

    # Reuse the upper-right civic building, making its purpose inspectable in the card.
    draw(22, 22, 26, 16, 6.2, profile['hall_color'], .25, profile['hall'])
    draw(22, 22, 28, 18, 6.7, GREEN, 6.2, 'civic_green_roof')
    draw(22, 22, 19, 10, 7.3, SOLAR, 6.7, 'civic_solar_roof')
    draw(22, 12, 26, 2, 3.8, INK, 3.5, 'civic_arcade')

    identity = profile['identity']
    if identity == 'Market and family commons':
        draw(-22, -4, 31, 21, .4, '#E8C8A8', .25, 'family_market_courtyard')
        draw(-22, -4, 32, 22, 4.8, '#D9A587', 4.5, 'family_courtyard_shade')
        for x in (-30, -15):
            for y in (-9, 1):
                draw(x, y, 8, 2, 1.1, IVORY, .9, 'market_overflow_table')
                draw(x, y - 2, 8, .65, .8, TERRACOTTA, .6, 'market_overflow_bench')
        for x in (-29, -12):
            draw(x, 28, 12, 8, 3.6, TERRACOTTA, .25, 'maker_repair_studio')
    elif identity == 'Daily services and food commons':
        draw(-22, -4, 31, 21, .4, '#BFD2C0', .25, 'homework_garden')
        for x in (-31, -18, -5):
            draw(x, 28, 9, 7, 3.3, '#C57C58', .25, 'local_food_kiosk')
            draw(x, 27, 10.5, 9, 3.8, SOLAR, 3.3, 'food_canopy')
        for x in (-30, -15):
            draw(x, -4, 9, 2, 1.1, IVORY, .9, 'outdoor_study_table')
            draw(x, -6.5, 9, .65, .8, GREEN, .6, 'study_bench')
        draw(-22, -4, 32, 22, 5, '#8CB7AC', 4.65, 'study_garden_shade')
    elif identity == 'Care and learning commons':
        draw(-22, -4, 31, 21, .4, '#BBC9AD', .25, 'quiet_care_garden')
        draw(-22, -4, 24, 14, .5, IVORY, .4, 'quiet_garden_walk')
        draw(-22, -4, 19, 9, .65, LEAF, .5, 'quiet_garden_planting')
        for x in (-33, -11):
            draw(x, -4, 1.1, 8, .9, TERRACOTTA, .65, 'care_rest_seat')
        draw(-21, 28, 29, 11, 4.6, '#A7B5CE', .25, 'reading_learning_pavilion')
        draw(-21, 28, 31, 13, 5, SOLAR, 4.6, 'reading_pavilion_roof')
        draw(22, 12, 4, .5, 3.4, WAYFINDING, .25, 'care_entry_marker')
    elif identity == 'Commuter and mobility commons':
        draw(-22, -4, 31, 21, .4, '#A7C5CE', .25, 'commuter_waiting_court')
        draw(-22, -4, 32, 22, 5.3, SOLAR, 4.9, 'commuter_waiting_canopy')
        for x in (-31, -20, -9):
            draw(x, -4, 1, 12, .9, TERRACOTTA, .65, 'commuter_rest_seat')
        draw(-30, 28, 14, 10, 3.8, INK, 3.5, 'cycle_shelter')
        for x in (-35, -32, -29, -26):
            draw(x, 28, .3, 6, 1.3, IVORY, .25, 'cycle_rack')
        draw(-11, 28, 12, 8, 3.3, TERRACOTTA, .25, 'commuter_refreshment_kiosk')
        draw(-11, 22.5, 5, .5, 3.5, WAYFINDING, .25, 'journey_information')
