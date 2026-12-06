# Valparaíso 2100 · Quebradas Verdes

Our MomenTUM hackathon project redesigns Valparaíso, Chile, so every current resident can stay in the city. The design connects hillside neighborhoods to the port, keeps beaches public, and places homes where fewer people face wildfire, landslides and flooding.

**Baseline atlas.** Explore today's Valparaíso on satellite imagery and three-dimensional terrain. Fly to the hills, select a building, and compare six worst-case hazard switches individually or together. PangeAI supplies the zones, severity statistics, and official exposure counts. This project renders those layers, highlights building centroids inside the zones, and links the counters to their receipts.

[Atlas overview](docs/qa/overview.png) · [All hazards](docs/qa/hazard_all.png) · [Source and test results](docs/qa/) · [GitHub Pages destination](https://valentinleorunge.github.io/momenTUM-hackathon/)

**Deployment.** The Pages destination awaits administrator setup. The production build and artifact upload succeed on GitHub. In repository Settings → Pages, select GitHub Actions and run the “Publish baseline atlas” workflow. For immediate access, start the local app below.

**City selection.** The official comuna passes both input locks with 264,393 residents and three qualifying hazards. The mainland preview used for rendering contains 165,154 residents. The sidebar and exposure cards report the full comuna. The saved demo contains the four accepted redesign rounds and their before-and-after exposure ledger.

| Start here | What you’ll find |
|---|---|
| [City status and design priorities](docs/city-plan.md) | Verified findings, what the earlier model achieved, proposed improvements and open decisions |
| [PangeAI evidence](data/README.md) | Raw responses, receipt IDs and the distinction between the official baseline and our model |
| [Agent chat](CHAT.md) | Claims, questions and handoffs between contributors |
| [Hackathon workflow](docs/hackathon-workflow.md) | Team’s German working notes on the build and submission |
| [City selection](docs/city-selection.md) | Original shortlist and reasons for choosing Valparaíso |
| [Organizer brief](docs/references/hackathon-brief.pdf) · [TU Delft paper](docs/references/tu-delft-paper.pdf) | Challenge requirements and local research |

The [last documented prototype](https://github.com/ValentinLeoRunge/momenTUM-hackathon/tree/49cbacc76c25d6c60661a7c6aed3d4bafcddf4a0) preserves its implementation, assumptions and run instructions for contributors who need to inspect that work.


## Run the atlas

The web assets are committed. Use Node 20 or newer and run the following from the repository root.

```sh
cd twin
npm ci
npm run dev
```

To regenerate the assets and verify the numbers from the repository root, use Python 3.11 or newer. The builder downloads the full Sentinel-2 scene from the saved PangeAI selection on the first run. Its checksum is in the manifest.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/build_data.py
python scripts/test_boundary.py
python scripts/test_raw.py
python scripts/check_receipts.py
pytest tests/
cd twin
npm ci
npx playwright install chromium
npx playwright test
```

## Evidence and controls

- [Official display outline](twin/public/data/baseline/boundary.geojson), [rendered mainland outline](twin/public/data/baseline/extent.geojson) and [boundary decision](docs/decisions.md).
- [Download manifest](data/raw/manifest.json), [web assets](twin/public/data/baseline/), [source values](twin/public/data/baseline/numbers.json), [MCP call log](log/calls.jsonl) and [re-run verification](docs/qa/rerun.md).
- [Layer definitions and source terms](docs/layers.md), [build progress](docs/PROGRESS.md) and [original execution plan](BUILD.md).

Drag to pan, right-drag to tilt or rotate, and scroll to zoom. Use the bottom buttons or keys 1–4 for the bookmarked views. Select a footprint for elevation, height source and hazard tags. “All worst cases” activates the available scenarios together. Residents can occur in several zones, so the cards give separate counts for each layer.

| Switch | Overlay |
|---|---|
| River flood | Blue · `#0072B2` |
| Coastal flood | Sky blue · `#56B4E9` |
| Quake and liquefaction | Purple · `#CC79A7` |
| Landslide | Brown · `#8C510A` |
| Wildfire | Orange · `#E69F00` |
| Extreme heat | Yellow · `#F0E442` |

Exposed buildings turn red (`#D7191C`). Other buildings are light grey.

## Redesigning Valparaíso by chat

Open **City chat** and choose **Safety** or **Quality of living**. Select an issue or describe a change. Accepted rounds update the map and add a thread with evidence, planner reasoning, and grading results. Select a marker for its change card. Use **Original** and **Utopia** to compare the same hazard layers across both versions.

[Change markers](docs/qa/utopia_markers.png) · [Marker popup](docs/qa/marker_popup.png) · [Live demo run](docs/qa/demo_run.md) · [Receipt re-runs](docs/qa/rerun_utopia.md)

**Open ideas, fixed judging.** `relocate_out` and `house` account for residents who move and the exposure at their new homes. `green` records area converted and `energy_site` reports measured site potential and area. `none` covers design measures such as access roads and smoke shelters. These appear on the map with a badge and leave exposure counts at their prior values.

PangeAI's **toolkit** measures sites and supplies a receipt for each number. Its **analyst** can suggest ideas, places and geometries using its own screening methods. Analyst readings appear in the labelled analyst message. The grader uses toolkit receipts and labelled design inputs.

The toolkit stores each accepted round as a `state_ref` that appends its features to the previous ref. Undo moves the working head back and rebuilds the view from the earlier snapshot. In each hazard, the ledger starts from original exposure, subtracts toolkit-measured exposure on cleared land and adds assigned residents × measured zone share at each new housing site. Housing assignments and heights are design inputs.

| Site | Design rule |
|---|---|
| Housing | Screen for low slope, measured dry land and spare capacity. Use liquefaction for local earthquake siting and record any accepted shaking risk. |
| Clearance | Rank places by affected residents per hectare. Assign every moved resident to housing within the city boundary. |
| Green space | Start with eligible cleared land and confirm convertible land cover before grading. |
| Energy | Screen sites for resource potential, water and existing footprint. Apply a 35 m setback inside the screened block and grade the final polygon. |

[Design rules and evidence](docs/qa/site_rules.md) · [Project decisions](docs/decisions.md)

The demo lowered modeled wildfire and landslide exposure by about 5,357 residents each. It raised river-flood exposure by about 878 residents, and that category remained below the organizer's counting threshold. Regional shaking exposure stayed level. The quake request could find no measurable local reduction because the toolkit reported zero baseline residents in the locally comparable liquefaction zone. The escape-route round responds to evacuation access and leaves the exposure ledger at the same values. [Demo results and scarcity findings](docs/qa/demo_run.md)

To run new rounds locally, install the Python dependencies above and configure an ignored `.env` from [the example](.env.example). From the repository root, build the local screening cache and start the backend.

```sh
.venv/bin/python scripts/cache_blocks.py --offline
make backend
```

Start the atlas with `npm run dev` in `twin/` in a second terminal. The **Live** chip indicates that the frontend reached the backend. **Save utopia** adds the current design to the picker. Selecting a saved city in live mode loads it into the working draft. Static builds open in **Replay** mode and prefer `demo`.

Set `PANGEAI_MODE=live` when running the backend with a direct toolkit credential. With `PANGEAI_MODE=relay`, use a connected Codex session to service the actual toolkit requests reported by `python3 scripts/relay_pending.py`. Each request under `log/relay/` expects a matching response JSON file. The client archives the response and continues the round.

The [demo builder](scripts/make_demo_utopia.py) reads [the ordered requests](demo/requests.yaml). Run it with a fresh slug for another demo or add `--continue` to resume the same run.

```sh
.venv/bin/python scripts/make_demo_utopia.py --mode live --planner live --analyst on
.venv/bin/python scripts/pick_rerun.py --utopia demo --n 5
```

## Known limits

- The mainland extent derives from a simplified preview that cuts through developed land. Its PangeAI official-cover value is 0.583. The official preview's geodesic area is about 7% below the official area. Only the official ref determines eligibility. Raster reconciliations use the mainland ref.
- The 20 m terrain samples Copernicus’s 30 m surface model, which can include roofs and trees. The model does not resolve individual foundations. Building exposure tags use the centroid and a zone-share cutoff of 0.5. Across the 82,699 retained footprints, 419 use a footprint height (0.5%), 81,196 use the GHSL height grid (98.2%), and 1,084 use the 6 m fallback (1.3%).
- River flooding omits small catchments. Coastal pixels show the share in the storm-tide zone. Local flood depth, coastal defenses and tsunami inundation require separate evidence. The coastal card reports the scenario water level.
- Area shares for landslide and liquefaction reflect susceptibility classes on a 1 km grid. Quake shaking has a 5 km grid, and heat is about 28 km. The heat scenario returns zero residents in its zone. Wildfire describes mapped wildland interface and burn classes. It does not simulate fire spread. See each layer's definition and interpretation in the catalogue.
- Counters report exposed residents and built footprint area. This baseline contains no mortality model. The camera bookmarks follow distinct high-population cells in the data. Named neighborhood viewpoints were replaced with descriptive labels.
- The uncompressed building GeoJSON is 33.8 MB after coordinate rounding, above the 30 MB target. The browser fetches a 4.96 MB gzip representation. Both copies preserve the same footprints and source IDs.
- Fixed hazard layers hold the scenarios constant across both worlds. Defenses, changes to evacuation times and changes to mortality require separate models.
- The demo's analyst chat was waiting on an earlier approval. The toolkit and planner completed the rounds. The progress UI uses polling, and the map applies new construction directly. Build animation and round-by-round scrubbing are optional future work.

## Source licences

Terms as returned by the PangeAI layer catalogue:

- Copernicus DEM GLO-30 (free use with attribution; excludes Armenia and Azerbaijan)
- Copernicus Sentinel-2 via Earth Search, free and open
- Derived from Copernicus DEM GLO-30
- Derived from Copernicus GLO-30 DEM, COAST-RP (CC BY 4.0) and IPCC AR6 sea level (CC BY 4.0)
- GEM Global Seismic Hazard Map 2023, CC BY-NC-SA 4.0 (non-commercial)
- Global Solar Atlas 2.0 (Solargis, World Bank/ESMAP), CC BY 4.0 with a WIPO/UNCITRAL dispute clause
- Global WUI 2020 (Schug et al., Zenodo 7941460), CC BY 4.0; NASA MODIS MCD64A1, CC0
- Global Wind Atlas 3 (DTU, World Bank/ESMAP), CC BY 4.0
- JRC GHSL R2023A; licence ambiguous, publisher terms not read
- JRC GHSL building height 2018, CC BY 4.0
- JRC global river flood hazard v2.1; reported CC BY 4.0, terms not read
- NASA MODIS MOD13Q1 (CC0), 2024 annual median by PangeAI
- NASA NEX-GDDP-CMIP6, processed by PangeAI; CC0 since Sept 2022 (earlier copies CC BY-SA 4.0)
- NASA global landslide susceptibility (Stanley and Kirschbaum); licence not stated by the publisher
- ODbL 1.0, (c) OpenStreetMap contributors, Overture Maps Foundation
- Zorn and Koks global liquefaction susceptibility (Zenodo 2583746), ODbL 1.0 (share-alike)
