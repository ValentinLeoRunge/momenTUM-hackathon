# Valparaíso 2100 · Quebradas Verdes

A redesign of Valparaíso, Chile, in which every current resident can stay. A chat assistant redesigns the city one request at a time, each change is graded against PangeAI's worst-case hazard data, and the result is a 3D twin you can fly through with every hazard switched on.

![Atlas overview](docs/qa/overview.png)

## 1. The challenge

We built this for PangeAI's **"Build Hard or Die Trying: Utopia vs the Earth"** challenge at the MomenTUM hackathon (TUM.ai Summit, San Francisco, 5–6 Dec 2026). The task is to take total control of a real city and turn it into a utopia that survives the real Earth:

1. **Pick a city** with at least 100,000 people and at least two real hazards in PangeAI's data.
2. **Read its Earth** with the PangeAI toolkit: floods, quakes, landslides, wildfire, heat, sun and wind.
3. **Design the utopia** so that every project sits where the numbers allow it.
4. **Build a digital twin**: a 3D city you can fly through and click.
5. **Give the Earth its turn**: switch on each worst case and show what still stands.

Three locks are absolute. **Everyone stays** (today's population is housed), hazards are judged at their **worst case** (1-in-500-year river flood, 1-in-1000-year storm tide plus 2100 sea level, 2041–2060 high-emission heat, quake, landslide and liquefaction maps), and the city has **≥ 100,000 residents**. Judges re-run random numbers from the tool-call log, and one made-up number zeroes a whole category. Scoring is Hazard-proof 30, Smart 15, Sustainable 15 and Flair 40.

**Why Valparaíso.** The official comuna holds 264,393 residents (PangeAI `check_city`). Its houses climb steep hills cut by ravines (*quebradas*), so the city has landslide, wildfire and flood exposure. [City selection](docs/city-selection.md) · [Full challenge notes](CONTEXT.md) · [Organizer brief (PDF)](docs/references/hackathon-brief.pdf)

## 2. What is special about our implementation

**Open ideas, fixed judging.** An LLM planner may propose any measure, in any place and any shape, including measures no menu lists. The method of judging each change is fixed. Every intervention declares an `effect_class`, and the backend derives the score from it, never from the planner:

| `effect_class` | Example | How it is scored |
|---|---|---|
| `relocate_out` | clear homes in a wildfire interface | toolkit-measured residents in each hazard zone are subtracted |
| `house` | terraced housing on a safe plateau | assigned residents × toolkit zone share at the site are added |
| `green` | park or forest on cleared land | toolkit area, greenness and land cover |
| `energy_site` | solar field | toolkit solar and wind atlas values on the site |
| `none` | firebreak, second access road, smoke shelter | drawn and explained, but never moves a count |

**Two halves of PangeAI, each used for what it does best.** The PangeAI **analyst** supplies ideas, named places and hotspot rankings. The **toolkit** supplies exact numbers with a receipt (`call_id`) for each. Analyst readings appear in the chat with a label. Only toolkit receipts enter the grade.

**Every round passes seven locks or is rejected.** A rejected round is never rendered and never saved. The locks check that everyone stays housed, that new sites lie inside the boundary, that geometry is valid and polygons do not overlap, that housing is safe (toolkit zone share below 0.5 unless the risk is explicitly accepted), that no counting hazard gets worse, that the request's goal is met or the reply honestly says no number moves, and that the city keeps ≥ 100,000 residents. A failed lock sends the plan back to the planner for repair.

**A receipt-backed ledger.** Every term in `ledger.json` names its source (`pangeai` with a `call_id`, or a labelled `design_input`). `scripts/check_ledger.py` recomputes every value from the saved responses and fails on any mismatch.

**PangeAI keeps track of the city's state.** Each accepted round is appended to a chained `save_shapes` ref, so the next round starts from the city as it now is. Undo moves the head back one round and keeps every old ref valid.

**A twin made to be judged.** It uses MapLibre with 3D terrain, a satellite base and 82,699 building footprints. Six worst-case switches (river flood, coastal flood, quake/liquefaction, landslide, wildfire, heat) can be shown alone or all together, and exposed buildings turn red. An **Original / Utopia** toggle compares both cities under the same hazards, and every change marker opens its reasoning, evidence and lock results.

**An honest outcome.** The saved demo cuts modeled wildfire and landslide exposure by about 5,357 residents each. River-flood exposure rises by about 878 residents and stays below the counting threshold. Shaking exposure is regional, so relocation inside the city cannot move it, and the demo says so. [Demo run](docs/qa/demo_run.md) · [Independent receipt re-runs](docs/qa/rerun_utopia.md) · [Site rules](docs/qa/site_rules.md) · [Decisions](docs/decisions.md)

### Where things are

| Part | Location |
|---|---|
| 3D twin (frontend) | [`twin/`](twin/) |
| Chat backend: round engine, planner, grading, ledger | [`backend/`](backend/) |
| City boundary | [official](twin/public/data/baseline/boundary.geojson) · [rendered mainland extent](twin/public/data/baseline/extent.geojson) |
| Tool-call log and receipts | [`log/calls.jsonl`](log/calls.jsonl) · [raw PangeAI responses](data/README.md) · [baseline numbers](twin/public/data/baseline/numbers.json) |
| Saved demo utopia | [`twin/public/data/utopias/demo/`](twin/public/data/utopias/demo/) · [requests that built it](demo/requests.yaml) |
| Data layers, terms and caveats | [`docs/layers.md`](docs/layers.md) |
| Build plans and progress | [`BUILD.md`](BUILD.md) · [`UTOPIA_CHAT_BUILD.md`](UTOPIA_CHAT_BUILD.md) · [`docs/PROGRESS.md`](docs/PROGRESS.md) |
| Film storyboard | [`presentation/STORYBOARD.md`](presentation/STORYBOARD.md) |

## 3. Run and test the simulation

Requirements: **Node 20+** and **Python 3.11+** (the receipt checks use `hashlib.file_digest`, which Python 3.10 lacks). Run every command from the repository root.

### 3.1 Open the twin (no credentials needed)

The web data are committed, so the twin runs on its own:

```sh
cd twin
npm ci
npm run dev          # open the printed URL, usually http://localhost:5173
```

Without the backend the twin opens in **Replay** mode with the saved `demo` utopia. Controls: drag to pan, right-drag to tilt or rotate, scroll to zoom, and keys 1–4 for bookmarked views. Switch hazards with the buttons at the bottom, toggle **Original / Utopia**, and click a marker or building for its numbers.

### 3.2 Run new redesign rounds (live)

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                                  # then fill it in, see below
.venv/bin/python scripts/cache_blocks.py --offline    # build the local screening cache
make backend                                          # FastAPI on http://127.0.0.1:8787
```

Start the twin in a second terminal (`cd twin && npm run dev`). The **Live** chip shows that the frontend reached the backend. Open **City chat** and choose **Safety** or **Quality of living**. Then pick an issue or describe a change in your own words. Accepted rounds update the map, rejected rounds show the lock that failed, and **Save utopia** adds the current design to the picker.

Settings in `.env`:

| Variable | Meaning |
|---|---|
| `PANGEAI_MODE` | `live` calls `PANGEAI_MCP_URL` with `PANGEAI_TOKEN`. `relay` writes requests to `log/relay/` for a connected agent session to answer (`python3 scripts/relay_pending.py` lists them). |
| `LLM_PROVIDER`, `LLM_MODEL` | `anthropic` (default model `claude-opus-5-5`; `ant auth login` works in place of a key) or `openai` |
| `ANALYST`, `ANALYST_WAIT_S`, `PANGEAI_ANALYST_CHAT_ID` | Enable the PangeAI analyst, set how long a round waits for it, and choose the chat to continue |

### 3.3 Test it

**Fast offline checks** (no credentials, a few minutes):

```sh
pytest -q -n auto --dist loadfile tests/     # 68 tests: schemas, round engine, locks, ledger, store, client
python3 scripts/check_receipts.py            # every logged receipt has its saved response; every number and download traces to one
python3 scripts/check_ledger.py --all        # recompute every saved utopia's ledger from its receipts
python3 scripts/check_links.py               # every relative README link resolves
```

**A whole simulation, offline.** The demo builder plays the ordered chat requests from `demo/requests.yaml` against recorded toolkit fixtures with a mock planner. It runs every round through planning, grading, locks and the state chain, then writes a run report under `log/utopia-work/fixtures/<slug>/`:

```sh
python3 scripts/make_demo_utopia.py --mode fixture --planner mock --analyst off --slug fixture-check
```

**Browser tests** (Playwright with software WebGL; slow but thorough):

```sh
cd twin
npx playwright install chromium
npx playwright test          # smoke, hazard switches, markers, chat, published demo
```

**Full regression gate.** This runs everything above plus a cache rebuild, a production build and a check that the baseline data are unchanged:

```sh
bash scripts/regress.sh
```

**Audit like a judge.** These commands need live PangeAI access. The first rebuilds the demo, and the second re-runs five random receipts of a saved utopia and compares them with the log:

```sh
.venv/bin/python scripts/make_demo_utopia.py --mode live --planner live --analyst on
.venv/bin/python scripts/pick_rerun.py --utopia demo --n 5
```

To regenerate the baseline atlas data from PangeAI (downloads a full Sentinel-2 scene on the first run), use `python scripts/build_data.py`, then `python scripts/test_boundary.py` and `python scripts/test_raw.py`.

## Known limits

Hazard maps are fixed worst-case layers, so seawalls, firebreaks and evacuation routes are drawn and explained but never change a count. Landslide and liquefaction come as 1 km classes, quake shaking on a 5 km grid and heat on a ~28 km grid, so relocation barely moves them. Wildfire, at 10 m, is where relocation really helps. Building exposure uses each footprint's centroid. GitHub Pages publishing awaits an administrator switching the Pages source to GitHub Actions. Until then, run the twin locally. Source licences and per-layer caveats are in [`docs/layers.md`](docs/layers.md).
