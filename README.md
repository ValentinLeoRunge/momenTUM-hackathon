# Valparaíso 2100 · Quebradas Verdes

Our MomenTUM hackathon project redesigns Valparaíso, Chile, so every current resident can stay in the city. The design connects hillside neighborhoods to the port, keeps beaches public, and places homes where fewer people face wildfire, landslides and flooding.

**Baseline atlas.** Explore today's Valparaíso on satellite imagery and three-dimensional terrain. Fly to the hills, select a building, and compare six worst-case hazard switches individually or together. PangeAI supplies the zones, severity statistics, and official exposure counts. This project renders those layers, highlights building centroids inside the zones, and links the counters to their receipts.

[Atlas overview](docs/qa/overview.png) · [All hazards](docs/qa/hazard_all.png) · [Source and test results](docs/qa/) · [GitHub Pages destination](https://valentinleorunge.github.io/momenTUM-hackathon/)

**Deployment.** The Pages destination awaits administrator setup. The production build and artifact upload succeed on GitHub. In repository Settings → Pages, select GitHub Actions and run the “Publish baseline atlas” workflow. For immediate access, start the local app below.

**City selection.** The official comuna passes both input locks with 264,393 residents and three qualifying hazards. The mainland preview used for rendering contains 165,154 residents. The sidebar and exposure cards report the full comuna. The redesigned city, the matched before-and-after comparison and the one-minute film are planned for the next round.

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

To run new rounds locally, install the Python dependencies above and configure an ignored `.env` from [the example](.env.example). From the repository root, build the local screening cache and start the backend.

```sh
.venv/bin/python scripts/cache_blocks.py --offline
.venv/bin/python -m uvicorn backend.app:app --host 127.0.0.1 --port 8787
```

Start the atlas with `npm run dev` in `twin/` in a second terminal. The **Live** chip indicates that the frontend reached the backend. **Save utopia** adds the current design to the picker. Static builds open in **Replay** mode and show any saved cities published with the atlas.

## Known limits

- The mainland extent derives from a simplified preview that cuts through developed land. Its PangeAI official-cover value is 0.583. The official preview's geodesic area is about 7% below the official area. Only the official ref determines eligibility. Raster reconciliations use the mainland ref.
- The 20 m terrain samples Copernicus’s 30 m surface model, which can include roofs and trees. The model does not resolve individual foundations. Building exposure tags use the centroid and a zone-share cutoff of 0.5. Across the 82,699 retained footprints, 419 use a footprint height (0.5%), 81,196 use the GHSL height grid (98.2%), and 1,084 use the 6 m fallback (1.3%).
- River flooding omits small catchments. Coastal pixels show the share in the storm-tide zone. Local flood depth, coastal defenses and tsunami inundation require separate evidence. The coastal card reports the scenario water level.
- Area shares for landslide and liquefaction reflect susceptibility classes on a 1 km grid. Quake shaking has a 5 km grid, and heat is about 28 km. The heat scenario returns zero residents in its zone. Wildfire describes mapped wildland interface and burn classes. It does not simulate fire spread. See each layer's definition and interpretation in the catalogue.
- Counters report exposed residents and built footprint area. This baseline contains no mortality model. The camera bookmarks follow distinct high-population cells in the data. Named neighborhood viewpoints were replaced with descriptive labels.
- The uncompressed building GeoJSON is 33.8 MB after coordinate rounding, above the 30 MB target. The browser fetches a 4.96 MB gzip representation. Both copies preserve the same footprints and source IDs.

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
