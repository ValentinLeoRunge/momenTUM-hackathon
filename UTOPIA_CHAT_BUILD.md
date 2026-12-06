# Valparaíso Utopia Chat — Build Plan (autonomous, phase 2)

> **For the user:** put this file in the root of the repo, next to `BUILD.md`. Open a coding agent there. It needs the PangeAI MCP server configured, plus permission to run shell commands, use the network and push. Copy `.env.example` to `.env` and fill it in (Phase C2 creates the example). Then say: **"Read UTOPIA_CHAT_BUILD.md and execute it."**
>
> This plan **replaces `UTOPIA_BUILD.md`**. If `docs/PROGRESS.md` already has `U<n> — DONE` lines from that plan, reuse what they built instead of rebuilding it, and write the mapping in `docs/decisions.md`.

---

## 0. Instructions for the agent: read this first

Phase 1 (`BUILD.md`) is finished and live: a baseline 3D twin of today's Valparaíso on GitHub Pages, with worst-case hazard switches, red buildings in a zone, and counters where every number traces to a logged PangeAI receipt.

**Phase 2 adds a chat that redesigns the city one request at a time.** In each round:

1. The user says **what to tackle** (a hazard, a quality topic, or anything in their own words) and **whether it should improve Safety or Quality of living**.
2. The backend asks **PangeAI** for feedback on that issue in the **current** state of the city. It asks in two ways at once:
   - the **toolkit** gives the exact numbers with receipts;
   - the **analyst** gives ideas, named places and suggested measures.
3. A planner model **designs a solution**. It is **not limited to a menu**: it may take suggested sites, take the analyst's hexes, or draw its own shapes, and it may invent new kinds of measures.
4. The **toolkit grades** the changed city. A ledger and a set of locks accept the round or send it back for repair.
5. The accepted round **changes the 3D city**. **Clickable markers** sit wherever something changed, and each one opens the reasoning. The round is also **saved to PangeAI** as a chained shapes ref, so the next round starts from the city as it now is.
6. The user can **save the utopia under a name** and load it again later. A script **builds a demo utopia automatically** from a list of chat requests.

An **Original / Utopia toggle** (plus a picker for saved utopias) switches between today's twin and a utopia. Phase 1's hazard switches work unchanged in both.

### 0.1 How to run: efficient, parallel, no time targets
There are no time budgets. **Be as fast as possible by working smart:**
- **Phases form a dependency graph, not a queue.** Each phase has a **Needs** line. Work on every phase whose needs are `DONE`, **in parallel**. In particular, **C6 (the UI) starts right after C1** and is built against fixtures while C2–C5 are built.
- **PangeAI is the slowest part.** Send independent PangeAI calls concurrently (the client allows 4 at once), never repeat a finished call (the cache in C2), and keep writing code while calls run. The analyst can take many minutes: **never block on it** (§0.7).
- Start installs (`pip`, `npm`, `playwright install`) **in the background** at the very beginning.
- Run tests in parallel (`pytest -n auto` with `pytest-xdist`, Playwright workers). Keep command output short (`| tail`, `--quiet`).
- Write small, plain code in one go. Don't refactor, and don't build features that aren't asked for.

Steps:
1. Read `BUILD.md` §0.5–0.8 once; those house rules still apply, except where §0.5 changes them.
2. Rebuild context from the repo: `docs/PROGRESS.md`, `docs/decisions.md`, `docs/layers.md`, `twin/public/data/baseline/numbers.json`, `hazards.json`, the tail of `log/calls.jsonl`.
3. If `docs/PROGRESS.md` has `C<n> — DONE` lines, you are resuming: skip those phases.
4. Make a todo list with C1–C7. A phase is `DONE` when its **Test before moving on** and the **regression gate** (§0.4) pass. Then:
   - append `C<n> — DONE — <note>` to `docs/PROGRESS.md`;
   - commit and push.
5. **Log wall time, don't police it.** `scripts/timing.py` appends `{phase, start, end}` to `log/timing.jsonl`, and the PangeAI client logs each call's duration. At the end, report the slowest calls and phases in PROGRESS. No checkpoints, no cuts because of time.
6. **Core first, extras after.** Build all core items (§0.3) before any extra. If an extra fails twice, skip it, note it under Known issues, and move on.
7. Stop and ask the user **only** in these cases:
   - **(a)** the backend can't reach PangeAI, and relay mode (C2) doesn't work either;
   - **(b)** there's no LLM API key in `.env`, or every real planner call fails;
   - **(c)** `git push` fails, or Pages breaks;
   - **(d)** an accepted round would change `city.residents_2025` or any file in `twin/public/data/baseline/`.

   Everything else: decide, write it in `docs/decisions.md`, keep going. An analyst waiting for an approval is **not** a reason to stop (§0.7).
8. If a test still fails after **2 fix attempts**, apply the phase's **If it fails** advice once more. If that doesn't work either, use the simplest honest fallback, note it under `Known issues`, and move on.

### 0.2 Dependency graph
| Phase | What | Needs |
|---|---|---|
| C1 | Groundwork, contracts, fixtures, regression gate | — |
| C2 | Backend, PangeAI client (toolkit + analyst), probes | C1 |
| C3 | City cache: blocks, baseline reads, issue catalog, analyst brief | C2 |
| C4 | Round engine: feedback, idea pool, open planner, geometry resolver | C3 |
| C5 | Grading, ledger, locks, state chain, utopia storage, data build | C4 |
| C6 | Twin UI: chat, change markers, toggle, utopia picker | **C1 only** (fixtures); final wiring after C5 |
| C7 | Demo script, real demo utopia, re-run check, README, deploy | C5, C6 |

### 0.3 Scope
**Core:**
- the chat (goal switch, issue chips **and** free text);
- toolkit feedback;
- the open planner with the geometry resolver, local checks and the repair loop;
- toolkit grading, the ledger and `check_ledger.py`;
- the locks;
- the state chain in PangeAI, and Undo;
- the 3D map change, the **change markers with reasoning popups**, and the reasoning in the chat;
- the Original / Utopia toggle;
- **saving and loading named utopias**;
- **the demo script**;
- replay mode on GitHub Pages;
- the regression gate.

**Extras** (build after the core, in this order):
1. the analyst's ideas in the planner and in the chat (§0.7);
2. analyst hexes as geometry (from its parquet table);
3. SSE progress (polling is enough);
4. marker clustering when zoomed out;
5. the fly-to camera on a card or marker click;
6. the build animation (cleared buildings fade, new ones rise);
7. the round slider.

### 0.4 Regression gate (after every phase)
`scripts/regress.sh` (written in C1) runs:
- `python3 scripts/check_receipts.py`;
- `pytest -q -n auto tests/`;
- `git diff --exit-code twin/public/data/baseline/` (**the baseline is never modified**);
- `cd twin && npm run build && npx playwright test tests/smoke.spec.ts tests/hazards.spec.ts tests/stress.spec.ts` (phase 1's specs, unchanged).

From C5 on it also runs `check_ledger.py --all` (every saved utopia). From C6 on it also runs the new chat specs. **Phase 2 must never break the baseline twin.**

### 0.5 House rules
All of phase 1's rules still hold. In particular:
- **No made-up or hard-coded numbers.** Every number on screen or in the chat comes from one of four places, and its ⓘ says which:
  - **toolkit:** a logged PangeAI toolkit call with a `call_id`;
  - **ledger:** arithmetic over logged toolkit values only, with every term listed;
  - **design input:** a value our plan chose (residents placed, building height, a slope limit), labelled "design input", never presented as measured;
  - **analyst (screening):** a number quoted from a PangeAI analysis digest, shown **only inside the analyst's labelled message**, with its `analysis_id`, and marked *"PangeAI analyst screening; not a toolkit receipt"*. It never enters the ledger, the counters or a lock.
- **Log every PangeAI call at once**, including pending and failed ones. Fetch links in the same turn they arrive (they expire after about 5 min). Repeat `pending` calls with **identical arguments**.
- **Never call a tool twice to read something already saved** in `log/responses/`.
- Okabe-Ito colours, with red `#D7191C` reserved for buildings in an active zone. New housing: white `#F7F7F7` with a bluish-green `#009E73` outline. Cleared blocks: dashed grey outline. Green land: bluish-green fill. Energy sites: yellow `#F0E442` outline. Unscored measures: hatched or dashed, in the colour of the hazard they target (grey if none), with a badge.
- `origin` stays `https://github.com/ValentinLeoRunge/momenTUM-hackathon.git`. Push to `main`.

**What changes from phase 1:**
- **A small backend is allowed**, only for running rounds and saving utopias: Python FastAPI in `backend/`. GitHub Pages stays static and plays the committed utopias in **replay mode**.
- `scripts/set_number.py` gets a `--numbers PATH` option. The default stays `twin/public/data/baseline/numbers.json`. `check_receipts.py` also checks every `twin/public/data/utopias/*/numbers.json` and every term of every `ledger.json`.

### 0.6 The core principle: "open ideas, fixed judging"
The planner may propose **anything**: any place, any shape, any kind of measure, including ideas nobody listed. What is fixed is only **how a change is judged**. PangeAI's hazard maps are **fixed worst-case layers**: a seawall doesn't change them. So every intervention declares an **`effect_class`**, and the backend derives from it whether the intervention is scored and how:

| `effect_class` | Meaning | Scored? | What the toolkit measures |
|---|---|---|---|
| `relocate_out` | buildings removed, residents move out | yes | residents (in zone) inside the polygon |
| `house` | new homes, with `properties.residents` and `built_m2` | yes | zone share at the site, echoed residents |
| `green` | land turned green (park, forest, buffer) | yes | area, `greenness`, `land_cover`, `tree_height` |
| `energy_site` | solar or wind siting | measured, adds no count | mean `solar_pvout` / `solar_ghi` / `wind_speed_100m` / `wind_power_100m` |
| `none` | everything else: firebreak, seawall, retention basin, second access road, native-species conversion, cool roofs, a new idea | **no** | nothing; drawn with the badge *"Design measure: not modelled by PangeAI, no effect on counts"* |

- The intervention **`type` is free text** (e.g. `"terraced housing on the plateau"`, `"second access road"`). Only `effect_class` is an enum.
- **The backend derives `scored` from `effect_class`**, never from the planner. Local checks catch mislabels, e.g. `house` without residents, or `green` on built-up land that isn't also cleared.
- **Safety** rounds aim to lower residents in a hazard zone. **Quality of living** rounds aim to raise a measured quality **without** making any hazard worse.
- **Honesty about scale.** If a zone holds more residents than the remaining safe land can house, relocation can't solve it. The reply must say so plainly and name the unscored measures that address the rest. **Read the real numbers**; don't assume them.

### 0.7 How PangeAI works (checked on 6 Dec 2026; recheck in C2)
PangeAI has **two halves**. Use each for what it's good at.

**A. The toolkit: exact, re-runnable, the judging yardstick.** Every finished answer has a `call_id`. `list_layers` returned `data_version 2026-12-02b`: 40 layers, 35 available. The five pending ones are `night_lights`, `travel_time`, `soil_carbon`, `street_heat` and `air_quality`; don't plan on them.

| Tool | What we use | Limits and behaviour |
|---|---|---|
| `save_shapes(features, append_to?)` | blocks, draft proposals, the **state chain** | ≤ 50 features **and** ≤ 2,000 vertices **in total** per call. `append_to` returns a **new** ref; the old ref stays valid (that is how Undo works). Every feature needs `id`. One invalid feature refuses the whole call. `properties.residents` (people placed) and `properties.built_m2` have a fixed meaning and are echoed by `read_sites`. **Never put `residents` on a clear polygon.** |
| `read_sites(sites \| sites_ref, layers, boundary_ref?, offset?)` | feedback per block, grading per intervention | ≤ 50 sites and ≤ 10 layers per call; fewer when the reply would pass 20,000 characters: keep calling with `offset = next_offset`. Polygons get area, statistics and, **per hazard, residents in the zone and `zone_share` on the same measure `check_city` uses**. With `boundary_ref`, each site says whether it lies outside. `pending` means call again with the same arguments (finished sites are kept). An unavailable layer comes back `null`. Layers can also be `distance_to:<kind>` (railways, substations, power_lines, power_plants, waterways, protected_areas). |
| `check_city(boundary_ref)` | the baseline yardstick | today's residents, the locks, residents and built m² per zone, green land, carbon. Knows only **today's** population, so the ledger grades a changed city. |
| `export_grid(area, layers, cell_m)` | fallback count of **total** residents in a polygon | summing the people band over a `shapes_ref` gives the exact population inside. At ≤ 100 m, `sum(population × <h>:in_zone)` = residents in zone. |
| `export_features(kind, area)` | roads (for access ideas), waterways, protected areas | ≤ 2,500 km², may be `pending`. |
| `list_layers` | names, units, zone rules | in `docs/layers.md`; don't call it again except for the C2 probe. |

Layer facts that matter here (from `list_layers`; confirm against `docs/layers.md`):
- `hot_days` is "no, city-wide" (27.8 km cells): no reducible count, so heat is unscored for relocation.
- `quake_pga` is compared "via liquefaction".
- `landslide`, `liquefaction` and `quake_pga` are coarse (1–5 km cells): relocation within a cell barely moves them.
- `wildfire` is 10 m: relocation can really change it.
- Quality layers available: `greenness`, `land_cover`, `tree_height`, `biomass`, `cooling_degree_days`, `solar_pvout`, `solar_ghi`, `wind_speed_100m`, `wind_power_100m`.

**B. The analyst: ideas, places and screening.** `start_analysis(message, mode, chat_id?)` → `get_analysis(analysis_id)`. What we know from the team's earlier Valparaíso analysis (chat `hj5caloo3ivslbktnqwcalym`):
- It works on **H3 hexes**, picks its own datasets and screening models (e.g. NASADEM, weighted wildfire scores), and its numbers **differ from the toolkit's**. Its screened WUI figure is not the toolkit's wildfire count. So **its numbers are never receipts.**
- It **proposes and places measures**, names places (cerros, quebradas, single-access settlements) and ranks hotspots. That is exactly the outside-the-box input the planner needs.
- Before working, it may ask a **clarification** (`answer_prompts` can answer that) and an **area / plan / anchor approval**, which **only the user can give**. The earlier chat already has an approved mainland area: **send follow-ups with that `chat_id`** (configurable as `PANGEAI_ANALYST_CHAT_ID`), and check in C2 whether a follow-up asks again.
- The digest can be **over 100,000 characters**. Save it to `log/analyst/<analysis_id>.json` and parse fields (`digest.analysis`, `digest.methodology`, `digest.resultSummary.tables|charts|thresholds|hexColumns`, `artifacts`). Never print it whole.
- `artifacts` can include a **parquet "Full hex table"**. `get_analysis_artifact` gives a 5-minute link: download it at once.
- It is **slow** (minutes or more). Rounds never wait on it longer than `ANALYST_WAIT_S` (default 120 s). A late answer still appears in the chat, and its ideas are offered to the next round.

**Open questions to settle in C2 from real responses** (answers in `docs/decisions.md`; **never estimate them**):
1. Does `read_sites` return the **total** residents of a polygon? If not, use `export_grid` with `population` at 100 m on that polygon's ref and sum the band (also a toolkit value with a `call_id`).
2. After `save_shapes(append_to=…)`, are the appended features read last, so that `offset = <old count>` reads only the new ones? If not, grade from a separate draft ref.
3. Does `read_sites`'s polygon area use the same unit as `check_city`'s `green_land`? If not, show green area on its own.
4. Does an analyst follow-up in the existing chat run without a new approval? How long does it take? Does it return a hex table with H3 ids?

### 0.8 The state, and how PangeAI knows it
- **Round 0** is the baseline. Round *n* (accepted) appends its final features to the previous state:
  `state_ref_n = save_shapes(features of round n, append_to = state_ref_{n−1})` (batched, each batch appending to the last ref).
- Every saved feature carries `{type, effect_class, scored, round, intervention_id}`, plus `residents` and `built_m2` for `house`. Unscored measures are saved too, so PangeAI holds the whole plan, but they never enter the ledger.
- **Analyst follow-ups** in later rounds mention the current `state_ref` and the round's changes in plain words, so PangeAI's own chat follows the state.
- The working utopia lives in `twin/public/data/utopias/_draft/` (gitignored). `state.json` holds:
  - `rounds[]`, each with its request, `state_ref`, `save_shapes` `call_id`s, feature count, ledger snapshot, analysis ids and status;
  - `head`, the current round.
- **Undo** sets `head` back one round. Nothing is deleted, and the old refs stay valid.

### 0.9 The ledger (cumulative over the rounds up to `head`)
For every hazard *h* that `numbers.json` has a `residents_in_zone` for:

```
utopia.residents_in_zone[h] =
    baseline hazard.<h>.residents_in_zone                         (check_city, call_id)
  − Σ over relocate_out polygons:  toolkit residents in zone h            (call_id per page)
  + Σ over house polygons:         properties.residents × zone_share h    (design input × toolkit value)
```

- `share[h] = residents_in_zone[h] / city.residents_2025`.
- `counts[h]` uses the **same threshold rule** as `check_city`, cited from `docs/layers.md` or the brief.
- **Green land** (only if C2 question 3 says the units match): baseline + Σ toolkit area of `green` polygons. Otherwise show green area on its own.
- **Energy:** only the toolkit mean of the energy layer on the sites, plus the sited area. **No derived totals** (they would need an efficiency constant, which is not allowed).
- Each round stores its **delta** (ledger at *n* minus ledger at *n−1*), as ledger keys.
- Every term in `ledger.json`: `{value, kind: "pangeai"|"design_input", call_id?, source_path, round}`. `scripts/check_ledger.py [--utopia SLUG | --all]` recomputes every value from the saved responses and fails on any mismatch, naming the key.
- City-wide hazards (no count in `check_city`, e.g. heat) are shown as "city-wide, not reducible by relocation", and get only unscored measures.

### 0.10 Locks (a round that fails one is rejected: never rendered, never saved to the state)
1. **Everyone stays:** across all rounds, Σ residents placed = Σ residents moved out (within 1e-6). So the total still equals `city.residents_2025`.
2. **Inside:** every `house`, `green` and `energy_site` polygon lies inside the boundary (`read_sites` with `boundary_ref` = `chosen_ref`).
3. **Geometry:** valid; scored polygons don't overlap each other or any scored feature already in the state; no `house` overlaps a `relocate_out` polygon.
4. **Safe housing:** no `house` polygon has toolkit `zone_share` ≥ 0.5 for any **counting** hazard, unless it is listed in `accepted_risks` with a reason and the ledger shows it. This is judged from **PangeAI's answer**, so freely drawn housing is fine as long as PangeAI says it's safe.
5. **No worse:** for every counting hazard, the new `residents_in_zone[h]` ≤ the previous round's value. This holds for Quality rounds too.
6. **Goal met or said honestly:** if the request's issue has a scored metric, its delta improves by more than 0. If it doesn't, the round is rejected, unless every intervention is `none` and the reply says plainly that no number moves.
7. **Challenge lock:** ≥ 100,000 residents.

---

## Phase C1 — Groundwork, contracts and the regression gate
**Needs:** —

**Goal:** Phase 1 is green, the data contracts are fixed as JSON schemas, and fixtures exist for every lock and for the UI.

**Do this:**
1. Start the background installs. Add to `requirements.txt`: `fastapi uvicorn[standard] httpx jsonschema mcp python-dotenv sse-starlette shapely pyarrow h3 pytest-xdist pyyaml`.
2. Write `scripts/timing.py` (§0.1) and `scripts/regress.sh` (§0.4), and run the gate. **If phase 1 is red, fix it first** and note what was broken.
3. Write `schemas/`:
   - `request.schema.json` (one chat message): `{goal: "safety"|"quality", issue: <issue id> | null, text: string ≤ 1,000 characters | null, constraints: {max_relocated_share: number | null, keep_historic_core: bool}}`. At least one of `issue` or `text` is set.
   - `issues.schema.json` (C3).
   - `feedback.schema.json`: `findings[]`, each `{id, issue, source: "toolkit"|"analyst", kind: "hotspot"|"safe_land"|"city_wide"|"scarcity"|"quality_gap"|"siting"|"idea", block_ids[], hexes[], place_names[], metrics: {<name>: {value, unit, call_id | analysis_id, source_path}}, text?}`, plus `based_on_round`.
   - `proposal.schema.json`: **the planner output, open-ended.** It stays within the provider's structured-output subset: every field required, `null` for unused values, `additionalProperties: false`, no `oneOf` at the root.
     - `interventions[]`, each:
       - `{id, type (free text), effect_class, geometry, addresses: [issue ids or "free"], answers_findings: [finding ids], idea_source: "suggested_site"|"analyst"|"planner", rationale, height_m | null, residents_share | null}`;
       - `geometry`: `{source: "candidate"|"blocks"|"h3"|"wkt"|"line_buffer", ids: [string] | null, wkt: string | null, buffer_m: number | null}`.
     - `accepted_risks[]`;
     - `reply`: `{headline, approach: "relocation"|"quality"|"unscored_only"|"mixed", explanation, limits}`.
   - `state.schema.json`, `ledger.schema.json`, `utopia_index.schema.json` (C5).
4. **No digits in the planner's text.** In `rationale`, `headline`, `explanation` and `limits`, the planner writes **no digits**. Numbers go in as tokens: `{n:<numbers key>}`, `{l:<ledger key>}`, `{f:<finding id>.<metric>}`. The UI resolves each token to its value and its receipt. `backend/tokens.py` validates them. (WKT coordinates and `buffer_m` are geometry, not text, so the rule doesn't apply to them.)
5. **Fixtures** in `tests/fixtures/`:
   - a fake `issues.json`, `blocks.geojson`, `candidates.geojson` and `feedback.json` (toolkit and analyst findings);
   - a recorded analyst digest (a trimmed copy of a real one, from C2 when it exists);
   - a **complete fake two-round utopia folder** (`state.json`, `ledger.json`, `buildings.geojson`, `interventions.geojson`, `markers.geojson`, `rounds/`), so C6 can start at once;
   - proposals:
     - `valid_safety`, `valid_quality`, and `valid_novel` (a new `type` with `effect_class: none`, drawn as a `line_buffer`);
     - one per lock in §0.10 that breaks only that lock;
     - `digits`, `bad_wkt` (self-intersecting), `mislabelled` (`house` without residents), `outside` (a geometry outside the boundary).

**Test before moving on:**
- `pytest tests/test_schemas.py`: every valid fixture validates; every invalid fixture fails **for its expected reason** (assert the error path).
- `pytest tests/test_tokens.py`: a token that resolves passes; an unknown key fails; a digit fails.
- The regression gate is green.

**If it fails:** if the structured-output rules are unclear, read the provider's current docs now (C4 needs them anyway) and simplify the schema.

---

## Phase C2 — Backend and the PangeAI client (toolkit + analyst)
**Needs:** C1

**Goal:** A FastAPI service with one logged PangeAI wrapper for both halves, proven with real probe calls that settle the open questions.

**Do this:**
1. `backend/`: `app.py`, `config.py` (reads `.env`), `pangeai.py`, `analyst.py`, `jobs.py`; later `cache.py` (C3), `feedback.py`, `geometry.py` and `planner.py` (C4), `ledger.py`, `state.py` and `store.py` (C5), and `prompts/planner.md`. Start it with `make backend` (port 8787, CORS for `localhost:5173` and `localhost:4173`).
2. `.env.example` (and gitignore `.env`):
   - `PANGEAI_MCP_URL`, `PANGEAI_TOKEN`, `PANGEAI_MODE=live|relay|fixture`;
   - `PANGEAI_ANALYST_CHAT_ID` (default empty; set it to `hj5caloo3ivslbktnqwcalym` if C2 shows follow-ups there need no new approval), `ANALYST=on|off`, `ANALYST_WAIT_S=120`;
   - `LLM_PROVIDER=openai|anthropic`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `LLM_MODEL`, `PLANNER_MODE=live|mock`.
3. **`pangeai.py`**: an MCP client over streamable HTTP (official `mcp` Python SDK) with one function, `call(tool, args)`, that:
   - logs **every** attempt to `log/calls.jsonl` in the phase-1 format (reuse `scripts/log_call.py`'s functions), plus `duration_s`;
   - saves responses to `log/responses/` and **returns the saved response instead of calling** when an identical finished call is logged (a `--rerun` flag bypasses this);
   - repeats `pending` with identical args, with backoff (honour `retry_after_s`), for at most 10 min;
   - follows `next_offset` until it is gone and returns every page with its own `call_id`;
   - downloads links immediately (reuse `scripts/fetch.py`'s function);
   - runs at most 4 calls at once (`asyncio.Semaphore`).
4. **`analyst.py`**:
   - `ask(message, chat_id?) → analysis_id` (`start_analysis`, `mode: "work"`);
   - `poll(analysis_id)` with backoff, which saves every digest to `log/analyst/`;
   - when status is waiting: answer clarifications with a neutral default (`answer_prompts`); for an area/plan/anchor approval, set the status `needs_user_approval` and stop polling;
   - `ideas(digest) → findings[]`, deterministic: it pulls the named places, hex ids, proposed measures and their text from `resultSummary.tables`, `hexColumns` and the analysis markdown, and keeps each number only as a quoted screening value with its `analysis_id`;
   - `hex_table(analysis_id)`: downloads the parquet artifact at once, if there is one (extra 2).

   Log analyst calls in `log/calls.jsonl` too (`call_id` null, `analysis_id` set).
5. **Modes:** `live` (the backend calls PangeAI), `relay` (the backend writes `log/relay/<n>.request.json`; **you** perform the call with your own PangeAI tool and save `log/relay/<n>.response.json`; `scripts/relay_pending.py` lists open ones), and `fixture` (recorded responses from `tests/fixtures/pangeai/`, used by all automated tests).
6. **API:**
   - `POST /api/rounds` (a request) → `{job_id}`;
   - `GET /api/jobs/<id>` → `{stage, stages_done[], messages[], error?}`;
   - `GET /api/jobs/<id>/events` (SSE, extra);
   - `GET /api/state`, `POST /api/undo`, `POST /api/reset`;
   - `GET/POST /api/utopias`, `POST /api/utopias/<slug>/load` (C5);
   - `GET /api/health`.

   One job at a time (409 otherwise). The stages are:

   `request → feedback ∥ analyst → planner → local_checks → grading → ledger → locks → (repair → planner …) → save_state → build → done | failed`
7. **Probes, all concurrent:**
   - `list_layers {"group": "hazard"}` (the reachability probe);
   - the toolkit questions 1–3: `save_shapes` two 300 m squares near the extent centroid (one with `residents`/`built_m2`, one without), `save_shapes` a third square with `append_to`, then `read_sites` on the new ref with `offset: 2`, layers `["population", <one counting hazard>, "greenness"]`, `boundary_ref` = `chosen_ref`;
   - question 4 (if `ANALYST=on`): one short neutral follow-up in `hj5caloo3ivslbktnqwcalym` ("Which three cerros have the most residents in the wildfire interface, and which measures would you place there?"). Record whether it asked for approval, how long it took, and the digest fields.

   If the live client fails, use relay. If both fail, stop and ask (§0.1, case a), and keep building against fixtures. Write all answers in `docs/decisions.md`, and save the responses as fixtures.

**Test before moving on:**
- `pytest tests/test_pangeai_client.py` against a fake MCP server:
  - `pending` is repeated with **byte-identical** args, and every attempt is logged;
  - `next_offset` pages are all fetched;
  - a repeated finished call is served from the cache;
  - a failure is logged with no `call_id`;
  - the semaphore holds at 4.
- `pytest tests/test_analyst.py` on the recorded digest:
  - `ideas()` is deterministic;
  - no analyst number lands in a field the ledger reads;
  - an approval prompt sets `needs_user_approval` without blocking.
- The probe calls are logged with `call_id`s, and `check_receipts.py` passes.
- `pytest tests/test_no_secrets.py`: no `.env` value appears in `twin/dist/`, the git index or `git log -p` (grep for the values, never print them).
- `curl localhost:8787/api/health` → `{ok: true, pangeai_mode, planner_mode, analyst}`.
- The regression gate is green.

**If it fails:**
- MCP handshake errors → check the transport (streamable HTTP vs SSE) and the auth header.
- Still nothing → relay mode.

---

## Phase C3 — City cache: blocks, baseline reads, issue catalog, analyst brief
**Needs:** C2

**Goal:** PangeAI has read every block of today's city **once**, the issue catalog exists, and the analyst's city-wide ideas are cached, so rounds only read what is new.

**Do this (send the toolkit wave and the analyst brief at the same time):**
1. **Blocks:** `scripts/blocks.py` cuts the **chosen boundary** into 500 m squares aligned to the 100 m population grid (a design rule), clipped and made valid. It keeps blocks with population > 0, green land or free land, merges the emptiest neighbours until there are ≤ 200, and writes `data/derived/blocks.geojson` with stable ids `b_<col>_<row>`.
2. **Save and read once:**
   - `save_shapes` in batches of ≤ 50 (≤ 2,000 vertices each), chained with `append_to` → `blocks_ref`. Blocks carry **no** `residents`.
   - Then two concurrent `read_sites` series on `blocks_ref` (all pages, `boundary_ref` = `chosen_ref`):
     - every hazard layer plus `population` and `slope`;
     - `greenness`, `land_cover`, `tree_height`, `solar_pvout`, `wind_speed_100m`, `built_surface`, `distance_to:protected_areas`, `distance_to:waterways`.
   - Write `twin/public/data/utopias/_cache/blocks_baseline.json`: per block and per layer, the values with `call_id` and `source_path`. It is rebuilt only when `data_version` changes.
3. **Issue catalog:** `scripts/issues.py` writes `issues.json` **from the data**, never from a hand-written list:
   - **Safety:** one issue per hazard in `hazards.json` (quake and liquefaction grouped). Metric: `residents_in_zone[h]` (lower is better). City-wide or coarse hazards are marked `relocation_effect: "none"|"weak"` from `grain_m` and `comparison`.
   - **Quality:**
     - `green` (metric: green area; layers `greenness`, `land_cover`, `tree_height`);
     - `solar` / `wind` (metric: the mean on chosen sites);
     - `heat_comfort` (no scored metric apart from green area; `cooling_degree_days` and `hot_days` as context);
     - `nature_access` (context only: `distance_to:protected_areas`).
   - Each entry: `{id, goal, title, metric | null, layers[], hint_effect_classes[], relocation_effect}`. Chips show these; **free text can ask for anything else**, and that request maps to `issue: null` and gets the closest metrics, or none.
4. **Analyst city brief (non-blocking, if `ANALYST=on`):** one analyst request, as a follow-up in `PANGEAI_ANALYST_CHAT_ID` (or a new chat): "For each worst-case hazard in Valparaíso and for green space, heat and energy: where are the worst places (named cerros, quebradas, hexes), and which concrete measures would you place where, including unusual ones?" Parse it with `ideas()` into `_cache/analyst_brief.json`. Every round can use it at once, without waiting for a new analysis.
5. **Suggested sites** (`backend/candidates.py`, deterministic): starting points the planner may use, **not a limit**. The housing kind starts from these:
   - `housing`: connected 100 m cells where every counting hazard's `in_zone` < 0.2 (a design rule), slope < a limit (a design rule; cite the source in `decisions.md`), not water, not used by the state. Merged into 1–6 ha polygons. Capacity = area × the 90th-percentile residents/ha of today's populated cells, minus the residents already there. `built_m2` per resident = Σ `built_surface` ÷ Σ `population` (two toolkit values with receipts).

   The other kinds:
   - `clear`: blocks ranked by residents in zone per hectare;
   - `green`: cleared blocks, ravine cells, low-greenness populated blocks;
   - `energy`: the best blocks by the toolkit mean;
   - `anchor` lines: wildfire upslope edge, steep populated landslide cells, the coastline in `flood_coast`, river-zone cells.

   They are recomputed per round from the state (used land drops out), with stable ids and sorted output. Every threshold is a **design rule** `R<n>` in `docs/decisions.md`.

**Test before moving on:**
- `pytest tests/test_cache.py`:
  - `blocks.geojson` and the suggested sites are deterministic (sha256 over two runs);
  - every cached value equals its `source_path` value in `log/responses/`;
  - every suggested housing site is valid, inside, non-overlapping and under the hazard limit;
  - `issues.json` validates and covers every hazard in `hazards.json`.
- **Consistency:** for each counting hazard, Σ block residents in zone is within **±2 %** of `numbers.json`. Write `docs/qa/feedback_consistency.md`. If it's off, check `next_offset` paging first.
- `docs/qa/screenshots/feedback_hotspots.png` (blocks shaded by residents in zone per hazard, with the analyst's named places as labels if present). **Look at it:** the hotspots sit on the hills and ravines, not in the sea.
- The regression gate is green.

**If it fails:**
- `save_shapes` refused → `make_valid`, drop slivers under 100 m², and retry that batch.
- Analyst asks for approval → leave the brief empty, note it, continue.

---

## Phase C4 — Round engine: feedback, idea pool and the open planner
**Needs:** C3

**Goal:** For any chat request, PangeAI feedback plus a pool of ideas go into one structured planner call that may propose anything. A geometry resolver and cheap local checks turn the proposal into valid shapes before any slow grading.

**Do this:**
1. **Feedback** (`backend/feedback.py`): **toolkit findings**, by rules and from the cache, with the state up to `head` applied (cleared blocks drop out; new features come in with the values the toolkit already returned for them in C5):
   - Safety: `hotspot` (the blocks holding ≥ 50 % of the hazard's remaining residents in zone), `city_wide`, `scarcity` (remaining housing capacity next to residents still in zone);
   - Quality: `quality_gap` (populated blocks with the lowest greenness, or the most heat exposure), `siting` (the best free energy sites);
   - both: `safe_land`.

   Read only layers the cache lacks. Every metric carries `call_id` and `source_path`.
2. **Analyst, in parallel:** if `ANALYST=on`, start a follow-up in the analyst chat. It says the request, the current `state_ref` and the previous rounds' changes in plain words, and asks for ideas for this issue. Wait up to `ANALYST_WAIT_S`. Findings of kind `idea` come from this answer if it arrived, plus the cached brief. A late answer is posted to the chat when it arrives and kept for the next round.
3. **Planner** (`backend/planner.py`, prompt in `backend/prompts/planner.md`):
   - **Read the provider's current structured-output docs now** (OpenAI Responses API with a strict JSON-schema text format, or Anthropic's equivalent) and use what they say, not memory. Record the provider, model and docs URL in `decisions.md`.
   - Inputs: the request, the issue entry, the toolkit findings, the analyst ideas (text, places, hexes; **no analyst numbers**), the suggested sites (ids, kind, capacity, zone shares; no raw geometry), a compact **block index** (id → centroid, residents, zone shares, greenness, slope), the current ledger values, the earlier rounds' headlines, and the effect-class table from §0.6.
   - Rules in the prompt:
     - **think beyond the suggestions.** Combine, reshape and invent; use the analyst's ideas; any `type` is allowed;
     - pick the honest `effect_class`;
     - geometry by reference where you can (`candidate`, `blocks`, `h3`), free `wkt` or `line_buffer` where needed;
     - house everyone you move (the backend allocates exact numbers);
     - never make a hazard worse;
     - put unscored measures where scored ones can't reach;
     - **no digits in text, use tokens**;
     - every intervention names the findings it answers;
     - the reply says what is solved by measured changes, what only by unscored measures, and **why**, citing scarcity.
   - One call per proposal or repair, low temperature, 120 s timeout, validated with `jsonschema`. Log to `log/planner.jsonl`: `{time, round, provider, model, prompt_sha1, input_sha256s, raw_output, valid, errors, attempt}`. `PLANNER_MODE=mock` replays fixtures in sequence.
4. **Geometry resolver** (`backend/geometry.py`), deterministic:
   - `candidate` / `blocks` → union of those polygons;
   - `h3` → hex polygons (the `h3` lib);
   - `wkt` → parsed;
   - `line_buffer` → the WKT line buffered by `buffer_m` in UTM 19S.

   Then `make_valid`, clip to the boundary, drop parts under 100 m², and simplify to the vertex budget. Record the resolved geometry and its source in the round.
5. **Allocation:** the backend, not the model, places residents. After grading, PangeAI's moved total is split over the `house` polygons in proportion to their capacity (area × the density rule) or to `residents_share` if the planner gave one (largest-remainder method). `built_m2` = residents × the C3 ratio. `height_m` is clamped to a design rule.
6. **Local checks** (before PangeAI):
   - schema and tokens;
   - every reference exists;
   - the geometry resolves and is valid;
   - no overlaps with each other or the state;
   - `effect_class` is consistent (`house` has capacity; `green` doesn't sit on built-up land unless it is also cleared);
   - house capacity ≥ the grid residents of `relocate_out`;
   - every intervention answers ≥ 1 finding.

   A failure goes back to the planner as a repair. **At most 2 repairs per round**, counting local and grading repairs together. Then the round fails with the reasons, and the state is unchanged.
7. **`rounds/<n>/reasoning.json`:**
   - the request;
   - the findings (toolkit and analyst, labelled);
   - the attempts (proposal → violations → repair);
   - the interventions (type, effect_class, scored, idea_source, rationale, findings answered, resolved geometry, and effects filled in C5);
   - the reply;
   - the planner log lines.

   Everything the model wrote is labelled **"Planner (AI-written)"**.

**Test before moving on:**
- `pytest tests/test_round_engine.py` (mock planner, fixture PangeAI):
  - the valid safety, quality and novel proposals pass the local checks;
  - each bad fixture fails for its reason;
  - repair → accepted; 2 failed repairs → `failed` with reasons and the state unchanged;
  - the geometry resolver is deterministic for every source, and the `h3` and `line_buffer` outputs are valid and inside the boundary;
  - the allocation sums exactly and is deterministic;
  - the feedback after a fixture round no longer lists cleared blocks as hotspots;
  - a request whose layers are all cached makes **zero** toolkit calls.
- **One real planner call** on the real feedback with a free-text request ("protect the upper cerros from fire without moving the historic core"): schema-valid within 2 min and logged. If it fails, add it to Known issues. (If every real call fails, that is §0.1 case b.)
- The regression gate is green.

**If it fails:**
- Schema refused by the provider → flatten nested optionals into required fields with `null`.
- The model writes digits → add one token example to the prompt.
- Free WKT keeps failing → tell the model to prefer `blocks`, `h3` or `line_buffer`.

---

## Phase C5 — Grading, ledger, locks, the PangeAI state chain and utopia storage
**Needs:** C4

**Goal:** The toolkit measures the proposal, the ledger and locks accept or reject it, an accepted round is appended to the state that PangeAI holds and is built into the twin's data, and utopias can be saved and loaded.

**Do this:**
1. **Draft save:** the scored polygons with `save_shapes` (batched, chained) → `draft_ref`. `house` polygons get a provisional `residents` from the grid; `relocate_out` polygons get **no** `residents`.
2. **Grade:** `read_sites {"sites_ref": draft_ref, "layers": [every counting hazard, "population", "greenness", "land_cover", and the energy layer if sited], "boundary_ref": chosen_ref}`, all pages. If C2 question 1 said no total residents, also `export_grid` the `relocate_out` polygons (population at 100 m) and sum the band.
3. **Ledger** (`backend/ledger.py`): allocate residents (C4 step 5), then build the snapshot with §0.9 over all rounds up to this one, plus the round delta. Every term has `kind`, `call_id`, `source_path` and `round`.
4. **Locks** (§0.10): write `{lock: pass|fail, detail, call_ids}` into the round. A failure goes back to the planner while repairs are left.
5. **Save the state (accepted rounds only):** `save_shapes` the final features (`house` with the **allocated** `residents` and `built_m2`, plus every unscored measure) with `append_to` = the previous `state_ref` → the new `state_ref`. Then `read_sites` the new features (at `offset` if C2 question 2 allows) so the echoed residents match the ledger. Record the refs, `call_id`s and the new `head`.
6. **Undo** (`POST /api/undo`): `head` −1 and rebuild. No PangeAI call is needed.
7. **Data build:** `python3 scripts/build_data.py --variant utopia --utopia <slug>` (reusing the phase-1 code) writes into `twin/public/data/utopias/<slug>/`:
   - `buildings.geojson`: baseline footprints **minus** those whose centroid lies in a `relocate_out` polygon, **plus** new slab buildings in each `house` polygon (a deterministic design rule, e.g. parallel slabs with 12 m gaps, total footprint = `built_m2`, height = `height_m`, `ground_m` from `terrain_best.tif`). Properties: `h`, `h_src` (`design_input` for new ones), `ground_m`, `z_<hazard>`, `src`, `round`, `intervention_id`.
   - `interventions.geojson`: every intervention up to `head` with `type`, `effect_class`, `scored`, `idea_source`, `round`, `addresses` and its resolved geometry.
   - **`markers.geojson`**: one point per intervention, at its `representative_point` (for lines, the midpoint), with `{intervention_id, round, effect_class, scored, title, icon}`. Markers for interventions very close together are offset deterministically so they don't stack.
   - `state.json`, `ledger.json`, `numbers.json` (direct toolkit values via `set_number.py --numbers`), `issues.json`, `rounds/<n>/` (request, feedback, reasoning) and `diff.json` (per hazard and quality metric: baseline vs utopia, as ledger keys).
   - Overlays stay the baseline overlays (the hazard maps don't change): referenced, not copied.
   - The same determinism and size rules as phase 1.
8. **Utopia storage** (`backend/store.py` and `scripts/utopia.py`):
   - **save:** `POST /api/utopias {name}` / `python3 scripts/utopia.py save --name "…"` copies `_draft/` to `twin/public/data/utopias/<slug>/` (slug from the name, unique), adds `meta.json` (`{name, slug, created_utc, rounds, head_state_ref, data_version, planner_model}`), updates `twin/public/data/utopias/index.json` (sorted by slug), and runs `check_ledger.py --utopia <slug>`. A failing check refuses the save.
   - **load:** copies a saved utopia back to `_draft/`, so the chat can continue from it (new rounds append to its `state_ref`).
   - **list** and **delete** (delete only removes the folder and the index entry; the logs stay).
   - **Persistence:** saved utopias are plain files in git, so committing and pushing makes them permanent and playable on Pages. Their `state_ref` also stays in PangeAI, so anyone can re-grade them.
9. `scripts/check_ledger.py`: `--utopia SLUG` or `--all`. Add `--all` to `regress.sh`.

**Test before moving on:**
- `pytest tests/test_grade_ledger.py` (fixtures):
  - the ledger recomputes exactly for one and two rounds;
  - each lock fixture is rejected **for its lock** (lock 5 against the previous round);
  - Σ placed = Σ moved, and the total = `city.residents_2025`;
  - undo restores the previous snapshot;
  - hand-editing one ledger value makes `check_ledger.py` exit 1 and name the key.
- `pytest tests/test_batching.py`: 120 features with 5,000 vertices split into valid calls, chained with `append_to`.
- `pytest tests/test_state.py`: the `state_ref` chain is linear; no `relocate_out` feature carries `residents`.
- `pytest tests/test_build_utopia.py`:
  - two builds give identical sha256s;
  - building count = baseline − cleared + new;
  - new footprint per block = `built_m2` (±1 %);
  - every intervention has exactly one marker;
  - `git diff --exit-code twin/public/data/baseline/`.
- `pytest tests/test_store.py`: save → load → save gives identical files; the index validates; a save with a broken ledger is refused.
- `docs/qa/screenshots/utopia_preview.png`: original and utopia side by side, with markers. **Look at it.**
- The regression gate is green.

**If it fails:**
- Echoed residents ≠ ledger → you saved before the final allocation. Re-save and re-read.
- An "outside" flag → that polygon touches the boundary; the resolver clips with an inward buffer (a design rule).
- Slabs spill out of the block → smaller slabs, more rows; never change `built_m2`.

---

## Phase C6 — Twin UI: chat, change markers, toggle and utopia picker
**Needs:** C1 (build it against the fixture utopia right away); wire it to the real backend after C5.

**Goal:** A user chats with the city, sees the changes **in the 3D city itself** with clickable reasoning, switches Original / Utopia, and saves or loads utopias. Every number is traceable.

**Do this:**
1. **Mode detection:** `live` if `fetch(VITE_BACKEND_URL + '/api/health')` answers within 1.5 s, otherwise `replay`. Show it in a chip.
2. **Chat panel** (a side panel; a drawer on narrow screens):
   - **Composer:** a **Safety / Quality of living** switch; issue chips for that goal (optional); a **free-text box** that can say anything ("make the port greener", "a second road out of Cerro X"); Send. Send needs a goal plus a chip or text.
   - **Thread, per round:**
     1. **You:** goal badge, issue and text;
     2. **PangeAI toolkit feedback:** finding cards with ⓘ receipts;
     3. **PangeAI analyst:** ideas, named places and quoted screening values, clearly labelled *"analyst screening; not a toolkit receipt"*. It may arrive later and then appends itself. "Needs your approval in PangeAI" if that happened (extra 1);
     4. **Plan (Planner, AI-written):** headline and explanation with tokens resolved, then one **change card** per intervention:
        - type, effect-class icon, scored/unscored badge, and the idea source ("from PangeAI analyst" / "planner's own idea");
        - "Answers:" links, the rationale;
        - the effect: ledger Δs with receipts, or "no effect on counts";
        - for housing, residents placed and height **labelled design input**;
     5. **Result:** "Saved to PangeAI as <state_ref>" (with the `save_shapes` `call_id`), the round's Δ per metric, the locks, and the attempts.
   - During a job: the stage list with ✓ and elapsed times, plus the relay status. On `failed`: the reasons, and the map stays unchanged.
   - Buttons: **Undo last round**, **Save utopia…** (asks for a name), **New utopia** (reset to baseline). Live mode only.
   - Header: "Planner text is AI-written. Every number is from PangeAI or our ledger; click ⓘ to check."
   - **Replay mode:** the thread of the selected saved utopia, read-only; the composer is replaced by a note that new rounds run locally (link to the README).
3. **The changes in the city itself:**
   - **Buildings:** cleared ones disappear, new slabs rise (extra 6 animates it).
   - **Intervention layers:** housing outline, dashed clear outlines, green fill, energy outlines, unscored measures hatched or dashed in their hazard colour.
   - **Change markers** (`markers.geojson`): a circle with an icon per effect class and the round number, scored in solid colour and unscored with a dashed ring, always on top and readable on the terrain. **Click a marker → a popup with the same change card as the chat** (what, why, the PangeAI finding it answers, the effect with receipts, design inputs) and a "Show in chat" link. Hover highlights the intervention's shape.
   - Clicking a change card in the chat highlights its shape and marker (and flies there, extra 5). Clicking a shape opens its popup.
   - Marker clustering when zoomed out (extra 4).
4. **Original / Utopia toggle + utopia picker:**
   - The picker lists `index.json` (plus the draft in live mode). On Pages, the default is the saved `demo` utopia.
   - The toggle swaps the `buildings` data with `setData` (it never re-adds the layer) and shows or hides the intervention and marker layers.
   - **Phase-1 hazard switches work unchanged in both worlds.** Red still means "in an active zone".
   - The round slider (extra 7) shows the state after round *k*, read-only.
5. **Counter cards:** in Utopia, each hazard card shows **original → utopia** (residents in zone and share), with Δ and an ⓘ that lists the ledger terms with their `call_id`s. The same goes for the quality metrics in the info panel. Every value has `data-key`, `data-source="numbers|ledger"` and a raw `data-value`.
6. **Token resolver:** `{n:…}` / `{l:…}` / `{f:…}` render as number spans with `data-key` and an ⓘ. An unknown token renders "—" with `console.warn` and never throws.
7. Extend `window.__twin` with `world`, `setWorld(w)`, `utopia`, `loadUtopia(slug)`, `send(request)`, `undo()`, `saveUtopia(name)` (the last three in live mode only), and `openMarker(intervention_id)`.
8. Panels are scrollable and usable from 1280×720 to 1920×1080.

**Test before moving on** (Playwright; backend mocked with `page.route` replaying recorded jobs; the data comes from the fixture utopia until C5 exists):
- `tests/chat.spec.ts`:
  - Send is disabled until a goal plus a chip or text is set;
  - a free-text-only request goes through;
  - a round: all stages ✓ → the thread blocks appear → `__twin.world` is `utopia` → the building count equals `buildings.geojson`;
  - a second round appends to the thread; undo restores the previous buildings exactly;
  - save → the picker lists the new utopia; loading it restores its thread and buildings;
  - every `[data-key]` `data-value` equals its value in the right `numbers.json` or `ledger.json`;
  - every unscored card has the badge and no effect numbers; no raw `{` is left in any text;
  - a failed job shows the reasons and keeps the world;
  - replay mode (health aborted): the picker, toggle, thread and markers work, read-only.
- `tests/markers.spec.ts`:
  - the marker count equals the intervention count;
  - clicking each marker (via `map.project()`) opens a popup with the right `intervention_id`, resolved tokens and the badge where unscored;
  - "Show in chat" scrolls to the matching card;
  - clicking a card highlights the matching marker.
- `tests/chat_stress.spec.ts`: 200 random toggles of world, utopia and hazards, plus `setAll(true)` and random marker clicks while jumping the camera to 10 random views, at 1280×720 and 1920×1080. **Zero console errors**, the final UI matches the state, and an `evaluate` round-trip takes < 2 s.
- Screenshots `docs/qa/screenshots/chat_thread.png`, `utopia_markers.png`, `marker_popup.png`, `utopia_all_hazards.png`. **Look at them:** the markers are readable on the slopes, the popups read clearly, and new housing isn't red with all hazards on (unless an accepted risk says so).
- The regression gate is green, including the new specs.

**If it fails:**
- Layers vanish on toggle → use `setData`; don't re-add layers.
- Markers hidden by terrain or buildings → use a symbol layer on top, with `icon-allow-overlap`, and add it last.
- `data-value` mismatch → formatting leaked into the raw value.

---

## Phase C7 — Demo utopia script, re-run check, README and deploy
**Needs:** C5, C6

**Goal:** One command builds a complete demo utopia with our real pipeline. It is committed, verifiable by re-runs, and is what Pages shows by default.

**Do this:**
1. **`scripts/make_demo_utopia.py`** runs the **same round engine in-process** (no server, no UI), so the demo is produced by our code and not by hand:
   - `--requests demo/requests.yaml` (an ordered list of chat requests), `--name "Valparaíso 2100 — demo"`, `--slug demo`;
   - `--mode live|fixture`, `--planner live|mock`, `--analyst on|off`, `--continue` (resume from the last accepted round if the run stopped);
   - per request: run the round and print its stages, decision, deltas and lock results; on `failed`, log the reasons and **go on to the next request** (the round is skipped, not faked);
   - at the end: save it as a named utopia (C5 store), run `check_ledger.py --utopia demo` and `check_receipts.py`, write `docs/qa/demo_run.md` (requests, accepted/failed, deltas, timings, slowest calls), and exit non-zero if nothing was accepted.

   `demo/requests.yaml` (edit it freely; the script reads only this file):
   1. Safety · the counting hazard with the most residents in zone (the script fills the id from `numbers.json`, not hard-coded) · "Move the most exposed homes to safe ground nearby, and protect what can't move.";
   2. Safety · the second-largest counting hazard · free text;
   3. Safety · free text only: "The cerros with a single road out are death traps in a fire. Fix that.";
   4. Quality · `green` · "Turn the cleared slopes into parks that also slow fire and runoff.";
   5. Quality · `solar` · "Put solar where it works best without taking safe housing land."
2. **Run it for real:** `python3 scripts/make_demo_utopia.py --mode live --planner live --analyst on`. If a run fails, fix the cause and re-run with `--continue`.
3. Commit `twin/public/data/utopias/demo/`, `index.json`, `demo/requests.yaml` and the logs. Pages defaults to `demo`.
4. **Re-run check:** `scripts/pick_rerun.py --utopia demo --n 5` picks 5 ledger toolkit terms and 5 utopia `numbers.json` keys from **distinct calls**. Re-call them with identical args (`--rerun` bypasses the cache), and write `docs/qa/rerun_utopia.md` (key, expected, got, old and new `call_id`, ✓/✗). Re-read the demo's final `state_ref` once and check that the echoed housing residents match the ledger. Run `check_ledger.py --all`.
5. **README**, a new section "Redesigning Valparaíso by chat":
   - what it does, in 5 lines, with `docs/qa/screenshots/utopia_markers.png` and `marker_popup.png`;
   - Safety vs Quality of living; chips **and** free text;
   - **"Open ideas, fixed judging"**: effect classes, scored vs unscored;
   - **PangeAI's two halves**: toolkit receipts vs analyst ideas, and why analyst numbers never enter the counts;
   - how PangeAI knows the state: the `state_ref` chain, Undo;
   - the ledger formula and "design input"; the design rules (a table from `decisions.md`);
   - **which hazards relocation can and can't solve**, from the demo's real replies and scarcity findings;
   - **saving and loading utopias**, and how to make a demo (`make_demo_utopia.py`, `requests.yaml`);
   - how to run live mode locally (`.env`, `make backend`, `npm run dev`), and relay mode;
   - Known limits: the hazard maps don't change with defences, analyst approvals, any skipped extras.
6. Push, wait for Pages (`gh run watch`), then run `BASE_URL=https://valentinleorunge.github.io/momenTUM-hackathon/ npx playwright test` (all specs, replay mode) against the **live** site.
7. Append the final summary to `docs/PROGRESS.md`:
   - the Pages URL;
   - the demo's rounds, `state_ref`s, locks and receipts;
   - original → demo per hazard and quality metric;
   - total wall time from `log/timing.jsonl` and the slowest PangeAI calls;
   - skipped extras;
   - "Next round".

   Then tell the user it's finished.

**Test before moving on:**
- `python3 scripts/make_demo_utopia.py --mode fixture --planner mock --analyst off --slug demo_fixture` runs in CI-like conditions and produces a valid utopia (then delete `demo_fixture`).
- `check_receipts.py`, `check_ledger.py --all`, `pytest tests/` and the regression gate all pass.
- All 10 re-runs match exactly, or a data_version change is documented and the demo is rebuilt from the new receipts. **Never edit a number by hand.**
- The live Pages site passes all Playwright specs in replay mode, showing the demo by default.
- Every relative link in the README resolves.

**If it fails:**
- 404 on `data/utopias/` on Pages → a file is gitignored (check that only `_draft/` and `_cache/` are) or a path's case is wrong.
- A re-run mismatch → compare the args with the logged ones and check the data_version, then rebuild from the new receipts.

---

## Next round (don't build now: these are pointers)
- **Whole-city re-grade:** one button that reads the full `state_ref` and rebuilds the ledger from that single read.
- **Branches:** fork a utopia at any round and compare two side by side.
- **The one-minute film tour (`?tour`):** fly original → demo along the change markers, round by round.
- **Slides:** figures only from `numbers.json` files and `ledger.json`; screenshots from `docs/qa/screenshots/`.
- **A satellite-model bonus:** detect informal hillside housing from `s2_scene.tif` to sharpen the clear ideas.