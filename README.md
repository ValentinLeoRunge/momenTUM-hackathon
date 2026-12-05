# Valparaíso 2100 – Quebradas Verdes

**Utopia vs the Earth** (TUM.ai MomenTUM × PangeAI). The same 264,473 people stay in Valparaíso, Chile, but move out of the ravines where fires and landslides hit, onto safe plateaus and into the safe, already-dense core. The emptied ravines become a green belt that also works as a firebreak.

| People in harm's way (worst case) | Today | Utopia | Change |
|---|---:|---:|---:|
| Landslide (class ≥ 3) | 140,706 | 41,562 | −70 % |
| Wildfire (WUI 1-4 or burned 2017-24) | 193,593 | 94,453 | −51 % |
| Storm tide 1/1000 + sea level 2100 | 357 | 0 | −100 % |
| River flood 1/500 | 100 | 0 | −100 % |
| Liquefaction | 0 | 0 | – |
| Earthquake (PGA ≥ 0.1 g) | 264,473 | 264,473 | city-wide, cannot be planned away |

- **Residents moved:** 100,415. Nobody leaves the boundary; the script checks that the population stays the same.
- **Where they go:**
  - Two new districts on safe plateaus: Meseta Sur (32,017 residents) and Alto Laguna Verde (13,619 residents), at 180 residents/ha.
  - 54,779 residents as infill in the safe dense core.
- **Retreat:** 25.4 km² of ravine cells become park.

How the numbers above were calculated:

- The "Today" column is our sum of the PangeAI 100 m grid (export_grid `d569d8d7e45832d4`) inside the mainland boundary. It matches PangeAI's own baseline (check_city `636d7db8eb25ea4e`: 264,393 residents; landslide 140,655; wildfire 193,467).
- The "Utopia" column is computed by `scripts/04_plan.py` on the same grid.
- PangeAI's tools score places, not moved populations, so there is no check_city receipt for "after". What the tools *do* confirm:
  - All new homes lie inside the boundary.
  - Their zone share is 0 for landslide, wildfire, both floods and liquefaction (read_sites `49e9af9acc61f3d8`, `c5ac1b5a518c0f81`).

## Smart & sustainable

| | Value | Source |
|---|---|---|
| Electricity demand | 1,217 GWh/yr | Assumption: 4.0 MWh per person, +15 % for 2041-60 cooling |
| Rooftop PV | 534 MWp, 896 GWh/yr | 8.9 km² of roofs that remain (GHSL built surface) × 0.06 kWp/m² × PVOUT |
| Wind | 5 × 4.2 MW, 55 GWh/yr | Cells with 7.7–9.3 m/s at 100 m, outside all zones, ≥ 500 m from homes |
| Ground PV | 14.1 MWp, 24 GWh/yr | 3 farms on flat, safe, treeless land |
| Local share | 80 % of demand | The rest comes from the national grid |
| Green area | 26,856 → 27,668 ha | −262 ha lost to new districts, +1,074 ha gained from the retreat parks |
| Biomass carbon lost | 3,049 t of 860,358 t | New districts avoid tree cover > 30 % |
| Shelters | 19, all ≥ 30 m a.s.l. and outside all zones | For the 124,043 residents still in a zone; mean distance 1,131 m |
| BRT line | 34.4 km, 7 stops | Routed on Overture roads; links the new districts with the port |

Receipts for the energy and land data:

- Energy and land grid: export_grid `104b936a25f56717`.
- Projects saved as save_shapes `09221d1af5830f21` (ref `6639b01d4c52b282`).
- Projects checked with read_sites `51b3857766c69e35`, `580ae8239bc959b2`, `2b7c6f4c95c5adc0` and `c1aa3468555ac9ab`.

## Digital twin

```bash
python3 -m http.server 8000 -d twin   # then open http://localhost:8000
```

The twin is built with MapLibre GL and runs on terrain from AWS Terrarium tiles. It shows 117,222 Overture buildings, extruded.

- **Heute / Utopie:**
  - Heute colours each building by the hazard zone it sits in.
  - Utopie removes the 42,955 buildings in retreat cells and adds procedural blocks of 5-7 floors in the new districts.
- **Worst-case switches:** one overlay per hazard. The overlays are the PangeAI in_zone layers on the 100 m grid.
- **Click** any project to open its numbers and the call_ids that back them.
- **Rundflug** (flythrough) runs a scripted camera tour. It is also the base for the film.

The twin needs internet access for MapLibre, the basemap and the terrain tiles.

## Reproduce

```bash
python3 -m venv .venv && .venv/bin/pip install rasterio numpy shapely scipy networkx pillow
.venv/bin/python scripts/01_boundary.py      # mainland polygon from OSM relation 110808 (for local masking)
.venv/bin/python scripts/02_baseline.py      # residents per hazard today
.venv/bin/python scripts/03_safe_ground.py   # safe = outside all zones, slope < 15°, > 3 m, not protected
.venv/bin/python scripts/04_plan.py          # retreat, new districts, infill, exposure after
.venv/bin/python scripts/05_payloads.py      # save_shapes payloads
.venv/bin/python scripts/06_systems.py       # energy, green, shelters, BRT
.venv/bin/python scripts/07_twin_data.py     # data for the twin (needs data/raw/buildings, see below)
```

What you need for these steps:

- **Raw inputs:** every raw input in `data/raw/` is a PangeAI export; the call log names the call that produced each file.
- **Building data:** `data/raw/buildings/` (104 MB) is not committed. Re-fetch it with the seven `export_features` calls in the call log.
- **Unit:** grid cells are in degrees and cover 0.832 ha each, not 1 ha. Every area and density uses that value.

## Repo

| Path | Content |
|---|---|
| `data/call_log.jsonl` | Every PangeAI receipt we used: tool, call_id, args, result (46 entries) |
| `data/boundary_mainland.geojson` | Mainland boundary used for local masking. The judged boundary is PangeAI ref `3f0ba727d07dd132` (find_place `7d9918b612b350a3`, 317 km², includes the Pacific islands). |
| `data/plan.geojson`, `data/systems.geojson` | All projects with their numbers |
| `data/plan_summary.json`, `data/systems_summary.json` | Headline numbers |
| `scripts/` | Pipeline 01-07, plus `calllog.py` to append receipts |
| `twin/` | The 3D twin (static site) |
| `BRAINSTORM.md` | City selection, with a check_city receipt per candidate |

## Design rules

These are our choices, not data:

- **New homes** go only on safe ground:
  - outside the landslide, wildfire, coastal flood and river flood zones;
  - slope < 15°, more than 3 m above sea level;
  - not in a protected area (this excludes the Reserva Nacional Lago Peñuelas);
  - tree cover < 30 %;
  - fully inside the boundary, with an 80 m inner buffer.
- **Retreat** empties whole cells, riskiest first: flood cells, then cells ranked by landslide + wildfire + slope/30. It stops when the new capacity is full.
- **Infill** goes only on cells that are already dense built-up (> 50 % "non-WUI dense built-up") and safe, up to 300 residents/ha.

## Honest limitations

- **Earthquake** covers the whole city, so its exposure cannot be reduced. All that helps is seismic building code and the shelters.
- **Tsunami is not in the toolkit data.** As a proxy we put shelters ≥ 30 m above sea level. Check this against the SHOA inundation maps.
- **The new districts sit on grassland plateaus.** The 2020 WUI map counts them as safe, but in reality they would become WUI once built. They need firebreaks, and the retreat parks are meant to work as these firebreaks.
- **Wildfire after = 94k** is still high, because large parts of the dense hills are WUI and there is not enough safe land to move everyone.
- **Infill at 300 residents/ha in the UNESCO-listed historic area** is dense and politically hard. We have not checked it against the heritage rules.
- **The BRT line runs partly through Viña del Mar,** outside the boundary. 45 % of its vertices lie in the landslide zone.
- **Energy assumptions** have not yet been checked against Ember/OWID: 4.0 MWh per person, wind capacity factor 0.30, 0.06 kWp/m² of roof.
- **Building heights in Overture are sparse here.** Buildings without a height are shown 4-8 m tall in the twin, a deterministic placeholder. The new blocks are procedural design, not data.
- **Dikes and seawalls** are not modelled by the tools, so we did not use them.

## Film

The film is still to come: one minute made with the demoreel plugin, recorded from the twin's flythrough.
