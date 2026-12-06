# PromptCity · Valparaíso 2100

**Prompt a change, and an AI planner redesigns the city and checks it against the worst the Earth can throw at it.**

PromptCity is an iterative, agentic city optimizer. You tell it what Valparaíso should change. It drafts a plan, PangeAI measures it, seven locks decide whether it stands, and the result appears in a 3D twin of the city where every worst-case hazard can be switched on. Every number on screen links back to the tool call that produced it.

![The redesigned city with the wildfire worst case switched on: the hazard card shows 5,357 fewer residents exposed, and the chat explains the round that did it](docs/readme/twin-utopia.png)

## The challenge

We built this for PangeAI's **"Build Hard or Die Trying: Utopia vs the Earth"** at the MomenTUM hackathon (TUM.ai Summit, San Francisco, 5–6 Dec 2026). Take control of a real city of at least 100,000 people, read its hazards with the PangeAI toolkit, design a utopia that survives them, and prove it in a digital twin.

Three rules are absolute: **everyone stays housed**, hazards are judged at their **worst case** (1-in-500-year river flood, 1-in-1000-year storm tide on 2100 sea level, 2041–2060 high-emission heat, plus quake, landslide and liquefaction maps), and the city keeps **at least 100,000 residents**. Judges re-run random numbers from the tool-call log, and a single made-up number zeroes a whole category. Scoring: Hazard-proof 30, Smart 15, Sustainable 15, Flair 40.

**Why Valparaíso.** 264,393 people (PangeAI `check_city`) live on steep hills cut by ravines (*quebradas*). Three in four live in the wildland–urban interface, and more than half live in a landslide class. Valparaíso is a city where design decisions actually move the numbers. → [City selection](docs/city-selection.md) · [Challenge notes](CONTEXT.md) · [Organizer brief](docs/references/hackathon-brief.pdf)

## How it works

**The planner can propose anything, but the grading never changes.** An LLM planner may propose any measure, in any place and shape, including ideas no menu lists. What it cannot do is score itself. Each intervention declares an `effect_class`, and the backend derives every number from PangeAI measurements:

| `effect_class` | Example | Scored from |
|---|---|---|
| `relocate_out` | clear homes from a wildfire interface | toolkit-measured residents and built area in each hazard zone, subtracted |
| `house` | terraced housing on a safe plateau | assigned residents × toolkit zone share at the site, added |
| `green` | park on cleared land | toolkit area, greenness and land cover |
| `energy_site` | solar field | toolkit solar and wind atlas values at the site |
| `none` | firebreak, second access road, smoke shelter | drawn and explained, never moves a count |

**Two halves of PangeAI, each doing what it is good at.** The **analyst** supplies ideas, named places and hotspot rankings, and they appear in the chat with a label. The **toolkit** supplies exact numbers, each with a `call_id` receipt. Only toolkit receipts enter the grade.

**Seven locks, or the round doesn't happen.** A round is accepted only if:
1. everyone stays housed;
2. every new site passes PangeAI's boundary check (shapes are kept 50 m inside the coastline so both outlines agree);
3. polygons are valid and do not overlap;
4. no new housing sits where a counting hazard's zone share reaches 0.5, unless the planner accepts that risk in writing;
5. no counting hazard gets worse;
6. the request's goal is met, or the reply says honestly that no count moves;
7. the city keeps at least 100,000 residents.

A failed lock goes back to the planner for repair. A rejected round is never rendered or saved.

**A ledger you can audit.** In the current design, modeled wildfire exposure falls from 193,467 to 149,696 residents and from 9,981,157 to 8,498,503 m² of building footprint. Modeled landslide exposure falls from 140,655 to 97,137 residents and from 5,647,029 to 4,179,039 m². The full comparison covers all seven hazard measures and traces each estimate to saved PangeAI receipts and labeled design inputs. [Current ledger](twin/public/data/utopias/current-best/ledger.json) · [Full hazard comparison and live rerun](docs/qa/current-best-judging-evidence.md)

**PangeAI holds the city's state.** Each accepted round is appended to a chained `save_shapes` ref, so the next round starts from the city as it now stands. Undo moves the head back one round, and every older ref stays valid.

**A twin built to be judged.** MapLibre with 3D terrain, a satellite base and 82,699 building footprints. Six worst-case switches (river flood, coastal flood, quake + liquefaction, landslide, wildfire, extreme heat) can be shown one at a time or all together. Buildings in harm's way turn red. **Original / Utopia** compares both cities under the same hazards, and every change marker opens its reasoning, evidence and lock results.

![Street level in the wildland edge: every building in the worst-case wildfire zone turns red](docs/readme/twin-wildfire-street.png)

**An honest result.** The saved demo is four accepted rounds: two for safety, two for quality of living. It moves 5,357 residents out of the wildfire and landslide zones into screened housing, which cuts both exposures by exactly that number. It then turns the cleared slopes into about 28 ha of parks and sites a 6.7 ha solar field on above-average sun. River-flood exposure rises by about 878 residents and stays below the counting threshold. Shaking is regional, so moving people within the city cannot change it, and the demo says so. → [Demo run](docs/qa/demo_run.md) · [Independent receipt re-runs](docs/qa/rerun_utopia.md) · [Site rules](docs/qa/site_rules.md) · [Decisions](docs/decisions.md)

**Valparaíso 2100 — Current best.** The latest saved design rehouses about 44,037 residents and combines terraced housing with landscaped refuges, cableway stations, and convertible clean-air bays. The exposure ledger measures the relocation. Refuge access and performance are shown as design targets. [Current design and evidence](docs/current-best.md)

**Round 6 adds four civic commons**, protected station approaches, water/energy service yards and maintained ravine edges. Open a commons from its map marker or the Round 6 city chat. Every active footprint, rendered structure and marker is constrained to the fixed shown boundary as well as the official municipality. The current boundary repair removes excluded coastal proposals; the active design has 222 features. [Design and evidence](docs/current-best.md#round-six--connected-civic-commons-safe-approaches-and-maintained-ravines)

### Where things live

| Part | Location |
|---|---|
| 3D twin (Vite + MapLibre) | [`twin/`](twin/) |
| Backend: round engine, planner, locks, ledger | [`backend/`](backend/) |
| City boundary | [official](twin/public/data/baseline/boundary.geojson) · [rendered mainland extent](twin/public/data/baseline/extent.geojson) |
| Tool-call log and receipts | [`log/calls.jsonl`](log/calls.jsonl) · [raw PangeAI responses](data/README.md) · [baseline numbers](twin/public/data/baseline/numbers.json) |
| Latest saved city | [`twin/public/data/utopias/current-best/`](twin/public/data/utopias/current-best/) · [Round 4 design and evidence](docs/current-best.md) |
| Data layers, terms and caveats | [`docs/layers.md`](docs/layers.md) |
| Build plans and progress | [`BUILD.md`](BUILD.md) · [`UTOPIA_CHAT_BUILD.md`](UTOPIA_CHAT_BUILD.md) · [`docs/PROGRESS.md`](docs/PROGRESS.md) |
| Film storyboard | [`presentation/STORYBOARD.md`](presentation/STORYBOARD.md) |

## Run it

You need **Node 20+** and **Python 3.11+** (the receipt checks use `hashlib.file_digest`). Run every command from the repository root.

### Explore the twin (no credentials)

All web data are committed, so the twin runs on its own:

```sh
cd twin && npm ci && npm run dev     # open the printed URL, usually http://localhost:5173
```

Without a backend, the twin opens **Valparaíso 2100 — Current best**. The original demo is available in the city picker. Drag to pan, right-drag to tilt, scroll to zoom, and press 1–4 (or use the bar above the map) to fly to the bookmarked hotspots. Hazard switches are in the left panel. Flip **Original / Utopia** in the header, click a change marker for its reasoning and evidence, or a building for its height and hazard zones. The ⓘ next to sourced numbers shows their evidence.

### Redesign the city by chat

```sh
python3.12 -m venv .venv && source .venv/bin/activate
python -m pip install -r model/advanced/requirements.txt
cp .env.example .env                                 # fill it in, see below
python scripts/cache_blocks.py --offline             # build the local screening cache
make backend                                         # FastAPI on http://127.0.0.1:8787
```

Start the twin in a second terminal (`cd twin && npm run dev`). If the page was already open, press **Reconnect** in the chat. The chat opens on the right: choose **Safety** or **Quality of living**, pick a hazard chip or write a request in your own words, and press Enter. You can follow each stage live (toolkit feedback → planner → local checks → grading → locks → saved state). Accepted rounds redraw the map, and rejected rounds name the lock that failed. **Undo last round**, **Save utopia…** and **New utopia** sit below the composer.

| `.env` variable | Meaning |
|---|---|
| `PANGEAI_MODE` | `live` calls `PANGEAI_MCP_URL` with `PANGEAI_TOKEN`. `relay` (default) writes requests to `log/relay/` for a connected agent session to answer (`python scripts/relay_pending.py` lists them). |
| `LLM_PROVIDER`, `LLM_MODEL` | `anthropic` (default; model defaults to `claude-opus-5-5`, and `ant auth login` works in place of `ANTHROPIC_API_KEY`) or `openai` (needs `OPENAI_API_KEY` and `LLM_MODEL`) |
| `PLANNER_MODE` | `live` (default) or `mock`, which replays fixture proposals |
| `ANALYST`, `ANALYST_WAIT_S`, `PANGEAI_ANALYST_CHAT_ID` | Turn the PangeAI analyst on or off, set how long a round waits for it, and choose the chat to continue |

## Test it

**Offline checks** (no credentials, a couple of minutes):

```sh
pytest -q -n auto --dist loadfile tests/   # 68 tests: schemas, round engine, locks, ledger, store, client
python scripts/check_receipts.py           # every number and download traces to a logged receipt
python scripts/check_ledger.py --all       # recompute every saved utopia's ledger from its receipts
python scripts/check_links.py              # every relative README link resolves
```

**A whole redesign, offline.** This plays the requests in `demo/requests.yaml` against recorded toolkit fixtures with a mock planner. Every round goes through planning, grading, locks and the state chain, and the run report lands in `log/utopia-work/fixtures/<slug>/`:

```sh
python scripts/make_demo_utopia.py --mode fixture --planner mock --analyst off --slug fixture-check
```

**Browser tests** (Playwright with software WebGL; slow but thorough):

```sh
cd twin && npx playwright install chromium && npx playwright test   # smoke, hazards, markers, chat, published demo
```

**Full regression gate.** Use the Python 3.12 environment and model requirements from setup above. The gate checks receipts, rebuilds the cache, runs pytest (including both satellite models), verifies that baseline data are unchanged, recomputes the ledger, and runs the production build and browser tests:

```sh
bash scripts/regress.sh
```

**Audit like a judge** (needs live PangeAI access). Rebuild the demo, then re-run five random receipts of a saved utopia and compare them with the log:

```sh
python scripts/make_demo_utopia.py --mode live --planner live --analyst on
python scripts/pick_rerun.py --utopia demo --n 5
```

To regenerate the baseline atlas from PangeAI (the first run downloads a full Sentinel-2 scene), run `python scripts/build_data.py`, then `python scripts/test_boundary.py` and `python scripts/test_raw.py`.

## Submission: satellite model bonus

**Judge sampling file:** [`model/advanced/results/finds.geojson`](model/advanced/results/finds.geojson). Review the same finds in the [GitHub judge gallery](model/advanced/JUDGES.md), or download and open the [offline Valparaíso Hazard Atlas](model/advanced/results/judge.html) to toggle PangeAI hazards over the two imagery dates.

On spatially held-out pixels, building AP was **0.642**, with **0.554 precision** and **0.754 recall** at the calibration-selected thresholds. These are pixel metrics against weak labels, not ground truth. See [model, validation and receipts](model/advanced/README.md). The [original RGB detector](model/README.md) is a baseline only; do not sample its finds for judging.

## Known limits

The hazard maps are fixed worst-case layers, so seawalls, firebreaks and evacuation routes are drawn and explained but never change a count. Landslide and liquefaction come as 1 km classes, quake shaking on a 5 km grid and heat on a ~28 km grid, so relocation barely moves them. Wildfire, at 10 m, is where relocation really pays off. Building exposure uses each footprint's centroid. The saved demo predates the built-area ledger term, so its ledger counts residents only. GitHub Pages publishing waits on an admin switching the Pages source to GitHub Actions; until then, run the twin locally. Licences and per-layer caveats are in [`docs/layers.md`](docs/layers.md).
