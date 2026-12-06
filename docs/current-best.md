# Valparaíso's current best utopia

**Valparaíso 2100 — Current best** is the terraced housing, protected ravines, inland transit/refuge concepts, weekly market and four distinct civic commons through Round 6. The current ledger starts from the official city baseline.

**Current fixed-boundary revision:** state `e8b9ec8bfea88217` contains **222 active features**. Max chose to keep the white shown outline (`baseline/extent.geojson`) fixed. The repair removed 23 excluded coastal/transit proposals and revised 11 others. Interior route segments stop within the permitted area; cable terminals were rebuilt at interior endpoints; the complete Portales transfer/refuge concept moved 56.5 m inland. No complete service or refuge coverage is claimed for excluded coastal destinations. The previous 245-feature snapshot remains archived. [Every change and reason](qa/displayed-boundary-revision.json).

The official commune remains the scoring boundary (`3f0ba727d07dd132`), but every active design footprint, structure, marker and removal ghost must also fit the fixed shown boundary. The boundary file itself is unchanged. All 222 intervention footprints, 1,355 architectural structures, 336 new building footprints and 222 markers pass containment checks; removal ghosts are clipped for display. Housing allocations, resident counts and scored hazard exposure are unchanged. Historical round descriptions below describe the earlier proposals where noted; the fixed-boundary revision controls the active model. [Boundary policy and approval](decisions.md).

| Modeled residents in zone | Official baseline | Current best |
|---|---:|---:|
| River flood | 102 | 26 |
| Coastal flood | 294 | 246 |
| Wildfire | 193,467 | 149,696 |
| Landslide | 140,655 | 97,137 |
| Earthquake shaking | 264,362 | 264,362 |
| Liquefaction | 0 | 0 |
| Extreme heat at the toolkit threshold | 0 | 0 |

The plan assigns about **44,037 residents** from 30 clearance polygons to 31 housing sites across the two relocation rounds. The 24 m height and housing capacity are design inputs. Round 3 holds 10% of its new capacity in reserve.

All seven grading locks passed in both relocation rounds. The city retains the official population, and every modeled hazard stayed level or fell. Round 1 used state ref `d4905886c26d6189`. Round 3 advanced the chain to `430d31523e64d034` with 167 total features and verified allocation readback at data version `2026-12-02b`. [Round 1 evidence](../twin/public/data/utopias/current-best/rounds/1/reasoning.json) · [Round 3 evidence](../twin/public/data/utopias/current-best/rounds/3/reasoning.json)

Every receiving site retains mapped regional shaking. Seismic engineering, ground verification, smoke protection, evacuation, and neighborhood-scale heat protection require separate work. The ledger reports exposure and can count one resident in several hazard zones.

Select **Valparaíso 2100 — Current best** in the live picker to continue from its accepted round. Static replay opens it by default. [Saved state](../twin/public/data/utopias/current-best/state.json) · [Ledger and receipt paths](../twin/public/data/utopias/current-best/ledger.json)

## Round two · Wildfire water supply and slope protection

Two concept districts near blocks `b_38_8` and `b_38_12` now show buried fire-water reserves, dedicated water connections, roof-edge sprinklers, deep-rooted low-fuel slope planting, and road-adjacent rockfall catch barriers. The map uses distinct colors and icons, and the cards explain how each measure works. The concept calls for collecting sprinkler runoff and discharging it away from unstable slopes. Route alignment, hydraulic design and rockfall source surveys are open engineering work.

| New metric | Current concept |
|---|---:|
| Cistern sites | 2 |
| Selected roof footprints | 20 |
| Proposed slope planting area | 8,527.6 m² |
| Rockfall barrier concepts | 2 |
| Mapped road within 20 m of a barrier footprint | 144.0 m |

The roof and facility counts describe the design inventory. Planting area comes from PangeAI's site readings. The road figure is the length of the atlas road lines clipped at a 20 m proximity band around both proposed barrier footprints in UTM 19S. It measures proximity. The southern sprinkler geometry overlaps the mapped wildfire zone. The northern sprinkler geometry has a zero wildfire zone share and represents design coverage beyond that zone.

PangeAI confirmed all ten concepts were within the editable mainland. Both cistern sites returned zero mapped zone share for river flood, coastal flood, landslide and liquefaction. The new state ref is `3378b14ee062570e`; readback receipt `c777b419b8e98b20` confirmed the new features. Both rounds passed all seven locks and round two's exposure deltas are zero. [Protection round evidence](../twin/public/data/utopias/current-best/rounds/2/reasoning.json) · [Terrain readings](../twin/public/data/utopias/current-best/rounds/2/feedback.json)

Both PangeAI analysts returned a metrics feasibility assessment. For wildfire, use minutes of usable water at design demand and the number of the 20 roofs still served during a pump, main or power failure. A hydraulic model must verify delivery and pressure. Compare ignition in the same wind-driven fire using a separate calibrated fire model. For landslides, use mapped steep-slope planting coverage and road proximity for screening. Compare erosion, rockfall runout and evacuation links that remain passable in the same storm after field verification and hydraulic and geotechnical modeling. Check sprinkler discharge and tank overflow in that same drainage assessment. [Wildfire metrics analysis](https://app.pangeai.com/chat/uwpy35jmkz12690npf7b7hds) · [Landslide metrics analysis](https://app.pangeai.com/chat/je24ricmkdp673g7jbmct1hr)

## Round three · A connected hillside city and public waterfront

Round 3 relocates 18,641 residents from 11 areas exposed to both wildfire and landslides to 19 permanently affordable terraces. Each terrace has a walking and utility corridor and a separate emergency-bus and utility corridor with distinct mapped street connections. The city adds four cableways, eight bus corridors, and seven public clean-air centers paired with seismic microgrids. The design target for prioritized clinical loads is 96 hours of autonomy.

The 11 cleared sites become green and drainage corridors with maintenance access, waste collection, and low-fuel native planting. Both hillside protection districts get dedicated gravity-fed fire water, controlled drainage, fuel management, and road sections protected from rockfall and runoff. The coast adds nine accessible uphill route concepts, public promenades and dunes at Las Torpederas and Caleta Portales, and wave conversion within the Molo de Abrigo breakwater. Almendral includes a civic waste-heat recovery network. [SENAPRED evacuation plan](https://bibliogrd.senapred.gob.cl/handle/1671/9094) · [Coastal study and beach locations](https://www.ssffaa.gob.cl/media/Informe-V04-CCCostas-Playas.pdf#page=24)

The housing allocation prioritizes nearby replacements within the screened capacity. About 18% of assigned residents move within 5 km on a straight-line basis, and the population-weighted mean is about 10.4 km. The map includes cross-town links and local services for these longer moves. The allocation measures distance between site polygons and leaves travel time and school or work continuity open. [Allocation and design details](../twin/public/data/utopias/current-best/rounds/3/reasoning.json)

Relocation is graded against the fixed atlas layers. Corridor passability, utility independence beyond the separate tie-ins, tsunami-route compliance, and fire, slope and coastal protection performance require their respective models. The new map features show the intended city in operation. PangeAI independently summed the supplied toolkit rows and reproduced the relocation totals and hazard deltas to rounding.

For the next design, PangeAI recommended guaranteeing school, care and job access for relocated communities, with an 80% target for retaining neighborhood ties or direct access to the original area. Its recommendations included everyday civic uses at the seven refuge sites, safe ravine overflow paths around bridges, and emergency loads independent of the harbor wave installation and Almendral heat network. [PangeAI Round 3 follow-up](https://app.pangeai.com/chat/v4vhrfaz95b7nfdbb3356qlo)

## Round four · Garden terraces and convertible stations

The 3D map adds 19 pairs of feeder platforms, four inland interchanges with convertible clean-air bays, four waterfront stations with elevated public refuges, and terminals and cabins along the four cableway corridors. Each of the 54 modeled platforms shows benches and separate waste and recycling bins. The feeder-stop cards link to their assigned shared refuge.

The new housing is drawn as bold stepped blocks with planted roofs, solar panels and bridges. The 3D additions express the intended architecture. The recorded housing footprint, residents and 24 m scoring input for Round 3 remain the basis of the housing ledger. The waterfront gets normally stowed flood controls at Las Torpederas and Caleta Portales, with independent access to the raised refuges. A breakwater energy concept shows wave chambers and the option to place tidal turbines where local measurements support them.

The design target is **five minutes to reach a protected level or a suitable refuge**, including accessible entry, ramps and queues. The map shows bay conversion and proposed refuge connections. Route times, grades, crowd capacity, structural performance, smoke filtration and emergency power autonomy need their respective models. PangeAI recommended visually distinct stop types, one-action egress, clear status lights, and hazard-specific wayfinding. The delivered design uses open feeder stops, inland convertible bays and elevated coastal refuge decks. [PangeAI convertible-stop critique](https://app.pangeai.com/chat/v4vhrfaz95b7nfdbb3356qlo)

Round 4 passed all seven locks and the saved state readback verified the new design geometry identifiers. State ref `2b4ecdd8522762fa` records 220 features across four rounds. The exposure table at the top of this page also applies to Round 4. [Round 4 reasoning and receipts](../twin/public/data/utopias/current-best/rounds/4/reasoning.json)

## Round five · Sábados en la Terraza Oeste

Select **Market plaza** in the map toolbar to visit the Saturday evening event beside the Western Terraces interchange. The design includes eight electric food-truck pitches, long shared tables and free seating, a covered dance stage, outdoor cinema, a shaded play zone within sight of family tables, and accessible restrooms. The weekly design schedule is 17:30–22:30. Start with family music, stagger dinner, dance and film changeovers, and stage late buses before the final programme ends. Rotating local-vendor slots and capped stall fees keep the event rooted in Valparaíso.

The plaza separates vendor service, family circulation, and its marked refuge aisle. A separate late-bus holding area clears the boarding space, and the plaza card links to the existing Western Terraces refuge. The generated passage clears the modeled boarding-platform footprints. This is a geometric check. Its step-free grade, crowd throughput, and complete five-minute time to refuge remain design checks.

PangeAI reviewed a family arrival peak, overlapping show changeovers, cable-car outage, a late bus rush, smoke and blackout, and evacuation. It flagged the queues and changeovers as the most likely conflicts. The toolkit screened both the market footprint and refuge passage, finding zero mapped wildfire, landslide, river/coastal flood and liquefaction share. Both retain mapped earthquake shaking. Source terrain averages about 11° for the plaza and 9° for the passage, so the design calls for a graded terrace and a separate access design. State ref `a115f4efd30f9fd4` adds the plaza and its passage. All seven locks passed and the exposure table carries forward. [PangeAI market review](https://app.pangeai.com/chat/v4vhrfaz95b7nfdbb3356qlo) · [Corridor and plaza readings](../log/responses/0b31fed4b9d22ce5.json) · [Round 5 reasoning](../twin/public/data/utopias/current-best/rounds/5/reasoning.json)


## Round six · Connected civic commons, safe approaches and maintained ravines

Open a commons from its map marker or the Round 6 city chat to visit one of four distinct microcommunity centers. **Western** supports the existing market with a shaded family courtyard, overflow seating and repair/maker workshops. **Northeastern** combines daily food stalls with a cooperative library/workshop and shaded study garden. **Central** combines ordinary community care rooms, a quiet planted garden and a separate reading pavilion. **Southern** provides an expanded commuter waiting canopy, cycle shelter, journey information, a refreshment kiosk and work lounge. All four retain shaded play, shared tables and accessible restroom concepts. Separate replacement-bus waiting areas include benches and sorted bins. Blue protected aisles link to the existing shared clean-air bays. Solar-storage service yards and dedicated water-reserve concepts sit outside play and waiting areas. Eleven existing cleared ravine parks now distinguish maintenance edges, recreation edges and reserved central drainage space.

The update adds **23 interventions**, bringing that version to **245 features** before the fixed-boundary repair. That version used PangeAI chain `a1c500ffe3a83fb4`; the original Round 6 ref `f5751f1b26545441` is preserved for comparison. Max authorized this microcommunity revision after discussing the analyst critique. All seven locks passed, the final toolkit readback matched the new identifiers, and every existing scored ledger value carries forward unchanged. No residents are added or moved by this round.

**Every addition is explicitly inside Valparaíso.** Local checks require the complete footprint and every rendered substructure to be covered by both the fixed shown boundary and detailed official municipal polygon, including unscored measures. The toolkit independently returned `outside_boundary: false` for all 23 new intervention footprints. The grading, publishing, asset-building and saved-city validation paths now reject outside-city designs. The clickable cards expose the toolkit boundary receipt under **Evidence**. [Round 6 evidence](../twin/public/data/utopias/current-best/rounds/6/reasoning.json)

The four commons returned zero mapped population and built surface, and zero zone share for wildfire, landslide, river flood, coastal flood and liquefaction. Regional earthquake shaking remains present. The geometric layout avoids accepted housing and the western market; its protected aisles avoid furniture, and its station approaches avoid modeled boarding platforms. These are spatial checks, not evidence of emergency performance. Vacant built-surface readings do not establish ecological suitability: retain native vegetation where possible and verify trees, habitat and drainage before detailed groundworks.

The approach lines are concepts on sloping terrain. Five-minute suitable refuge access and ten-minute home-to-transit access remain targets requiring pedestrian and crowd models. Local yard loads are listed per site, with protected-refuge supply assigned to the existing microgrids. No backup duration is claimed for the new yards; energy and water sizing remain open. Ravine zoning is schematic, not a computed flow path or proof of debris interception. The open play canopy and civic rooms are not certified smoke refuges. [PangeAI concept critique](https://app.pangeai.com/chat/v4vhrfaz95b7nfdbb3356qlo)

The revised layouts follow Max’s preference for microcommunities with distinct daily roles. The replacement program, rationale, approval and limitations are recorded in the [decision log](decisions.md). A [post-update PangeAI review](https://app.pangeai.com/chat/v4vhrfaz95b7nfdbb3356qlo) was requested after the revised state was saved (analysis `9d05b2a0-9052-4df6-a6f4-ccaa6f0bf42b`).
