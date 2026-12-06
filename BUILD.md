# Valparaíso Digital Twin — Build Plan (autonomous)

> **For the user:** put this file in the root of your clone of `https://github.com/ValentinLeoRunge/momenTUM-hackathon.git`. Open Claude Code there with the PangeAI MCP connector on and say: **"Read BUILD.md and execute it."**

---

## 0. Instructions for the agent: read this first

You are the coding agent for a hackathon team. Build a **baseline 3D digital twin of today's Valparaíso, Chile**: a city on real terrain, built only from PangeAI toolkit data, that you can fly through and click. It has one switch per worst-case hazard, and every number on screen can be traced to a logged receipt.

The plan has **7 steps**. Do them on your own, in order, without waiting for approval between steps. **Target: finished in about 3 hours.**

### 0.1 How to run
1. Run `python3 scripts/clock.py start` as early as possible (write the script first, see Step 1). Make a todo list with the 7 steps.
2. If `docs/PROGRESS.md` already exists, you are resuming:
   - Skip the steps marked `DONE`.
   - Rebuild your context from the repo: `docs/decisions.md`, `log/calls.jsonl` and `numbers.json`.
3. For each step:
   - Do the work under **Do this**, then run its **Test before moving on**.
   - When the tests pass, run `python3 scripts/clock.py done N` and append `Step N — DONE — <note>` to `docs/PROGRESS.md`.
   - Commit, push, and go straight on.
4. **Keep the order of the steps.** While a slow PangeAI call is running, you may write code for the current step or the next one, but a step is only `DONE` when its own tests pass.
5. Stop and ask the user **only** in these cases:
   - **(a)** A lock fails in Step 2: fewer than 100,000 residents or fewer than 2 counting hazards.
   - **(b)** You can't push to GitHub, or GitHub Pages can't be enabled.
   - **(c)** PangeAI is unreachable for more than 10 minutes.

   For everything else, decide yourself, write the decision in `docs/decisions.md`, and keep going.
6. If a test still fails after **2 fix attempts**, apply the step's **If it fails** advice once more. If that doesn't work either, use the simplest honest fallback, note it under `Known issues` in `docs/PROGRESS.md`, and move on.

### 0.2 Efficiency: PangeAI is the bottleneck
- **Assume every PangeAI call is very slow.** Make as few calls as possible and run independent calls **in parallel**: several tool calls in one message. The full call plan is in 0.6. Don't make calls that aren't in it, except for repeats of pending calls and the re-runs in Step 7.
- **Never call a tool twice to read something you already have.** Read the saved response in `log/responses/` instead.
- **While waiting on PangeAI, keep working**: write scripts, scaffold the web app, or run installs in the background.
- **Write small, plain scripts in one go.** Don't refactor, don't add features that weren't asked for, and run only the listed tests.
- Keep command output short (`| head`, `--quiet`).

### 0.3 Time checker
`scripts/clock.py` (Step 1) holds **soft checkpoints**. Each one is the cumulative time since `start` by which that step should be done:

| Step | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| Done by | 0:10 | 0:30 | 1:00 | 1:30 | 2:10 | 2:40 | 3:00 |

- `clock.py done N` prints the elapsed time and the step's status: `ON TRACK` or `BEHIND by X min`.
- `clock.py check` also scans `log/calls.jsonl`. It flags any PangeAI call that took more than **5 min** from its first try to its finished answer (pending repeats included), and flags total PangeAI waiting over **45 min**.
- Run `clock.py check` after every PangeAI wave as well as at every step end.

**If it prints `BEHIND` or `SLOW`:**
1. **Tell the user straight away** in the chat with a short message starting `⚠️ TIME CHECK`: where you are, how far behind, the slow calls, and what you'll cut.
2. Append the same message to `docs/PROGRESS.md`.
3. **Cut scope using the list in 0.4, and keep going.** Don't wait for a reply.

### 0.4 Scope: core first, then extras
**Core (never cut):**
- terrain with relief;
- extruded buildings;
- one switch per worst-case hazard, plus "All worst cases";
- PangeAI overlays;
- buildings in the zone turning red;
- counters from `numbers.json` with receipts;
- the deploy to GitHub Pages;
- the receipt checks.

**Extras, built after the core and cut in this order** (the first item goes first) if you're behind:
1. the flood fade-in animation;
2. roads and waterways layers;
3. the city info panel (solar, wind, green land);
4. the 20 m crisp wildfire and coastal overlays (fall back to 100 m);
5. the building click panel;
6. camera bookmarks (keep plain orbit, zoom and fly).

Implement as many extras as time allows. Note every cut item in PROGRESS and in the README's Known limits.

### 0.5 House rules (they apply in every step)
- **No made-up or hard-coded numbers or city facts.** Every number the twin shows comes from a logged PangeAI call. Place facts you need, such as neighbourhood coordinates, come from PangeAI data or web research with the source written in `docs/decisions.md`. If something is missing, fetch it; never guess. Judges re-run random numbers from the log, and **one invented number zeroes that whole category.**
- **Log every PangeAI call immediately**, including pending and failed ones. Save the tool's full JSON result to `/tmp/resp_<n>.json`, then run `python3 scripts/log_call.py ...`.
- **Download links expire after about 5 minutes.** Fetch every link with `scripts/fetch.py` in the same turn you receive it. If one has expired, repeat the identical call and fetch it at once.
- If a tool says "call again" or returns `pending`, repeat it with **identical arguments**.
- The twin reads numbers **only** from `twin/public/data/baseline/numbers.json`, and that file is written **only** with `scripts/set_number.py`.
- **Keep it simple.** A static site plus a few Python scripts. No database, backend or tile server.
- **Later rounds** (PangeAI feedback, a "utopia" version, the one-minute film tour, slides) will add `twin/public/data/utopia/` next to `baseline/`. Don't build them now. Just keep all city data in `twin/public/data/baseline/` and all numbers in that folder's `numbers.json`.
- **GitHub:** `origin` must be `https://github.com/ValentinLeoRunge/momenTUM-hackathon.git`. Keep any existing content in that repo, work next to it, and push to `main`. The expected Pages URL is `https://valentinleorunge.github.io/momenTUM-hackathon/`. Confirm it with `gh api repos/ValentinLeoRunge/momenTUM-hackathon/pages`.

### 0.6 The call plan (all PangeAI calls, in parallel waves)
| Wave | Calls, in parallel | Needs |
|---|---|---|
| A (Step 2) | `find_place` Valparaíso, Chile · `list_layers {}` | — |
| B (Step 2) | `check_city` on the official ref. **Only if the boundary has islands:** `save_shapes` mainland, then `check_city` mainland vs official | wave A |
| C (Step 3) | `export_grid` 100 m (all hazards + people) · `export_grid` 20 m tiles (terrain + crisp hazards) · `read_sites` (intensities + info) · `find_scenes` · `export_features` ×3 (buildings, roads, waterways) | wave B |
| D (Step 7) | 5 random re-runs + 1 `check_city` re-run | everything |

That comes to about 15–20 calls in total, plus pending repeats and any split children.

### 0.7 Challenge facts ("Build Hard or Die Trying: Utopia vs the Earth")

**Locks.** Break one and the project scores 0.
- **Everyone stays:** today's population (GHSL 2025) stays housed inside the city boundary.
- **Worst case only:**
  - river flood: 1-in-500-year
  - coastal flood: 1-in-1000-year storm tide on 2100 sea level
  - heat: 2041–2060 under high emissions
  - quake + liquefaction maps
  - landslide map
  - wildfire map
- **At least 100,000 residents and at least 2 real hazards.** A hazard counts when ≥ 10,000 residents (or 5 % of the city, if that is fewer) live in its zone. Quake shaking and liquefaction count as one hazard.

**Judging.**
- Points: Hazard-proof 30, Smart 15, Sustainable 15, Flair 40, plus a +10 bonus for a satellite model.
- Judges see only the GitHub repo and what it links to.
- **The twin must open and play the worst cases, or it is not judged.**
- **Judges will test every relevant catastrophe at maximum intensity ("11 out of 10"):**
  - every hazard switch must show PangeAI's worst-case scenario, not a milder one;
  - all of them must be able to run at once;
  - the app must survive hammering: rapid toggling, flying while everything is on, and different screen sizes.

**PangeAI tools and limits** (from the brief; the tool descriptions are authoritative):

| Tool | Use | Limits and behaviour |
|---|---|---|
| `find_place(name, country?, admin_level?)` | boundary ref plus outline | one match per call; call again with `admin_level` if it's the wrong level |
| `save_shapes(features, append_to?)` | save our own shapes, returns a ref | 1–50 features, ≤ 2,000 vertices per call; each feature needs `id` |
| `check_city(boundary_ref, official_ref?)` | residents, locks, per-hazard residents and **built m²** in zone, green land, carbon, `official_cover` | ≤ 10,000 km², ≤ 64 grid tiles; may return pending |
| `read_sites(sites \| sites_ref, layers, boundary_ref?)` | values and statistics at points or polygons | ≤ 50 sites, ≤ 10 layers |
| `export_grid(area{bbox\|shapes_ref\|point+buffer_km}, layers, cell_m)` | GeoTIFF, EPSG:4326 | ≤ 10 layers; one cell size per call (10/20/50/100/200/500/1000 m); ≤ 1,000,000 cells **and** ≤ 16,000,000 cells across bands; ≤ 64 grid tiles |
| `export_features(kind, area)` | GeoJSON of buildings, roads, waterways, … | ≤ 2,500 km², ≤ 150,000 features. If too big, the error lists up to 4 child areas: export each one. May return pending (wait `retry_after_s`, then repeat) |
| `find_scenes(point, start, end)` | link to the least-cloudy Sentinel-2 10 m true-colour scene | whole scene; clip it yourself |
| `list_layers(group?)` | every layer with its unit, grain, worst case and zone rule | — |

Every finished answer carries a `call_id` (the receipt). A call can run for up to 45 s before it says "call again".

**`export_grid` behaviour** (from its tool description; check this against the tool description you see):
- `population` and `built_surface` come out **summed per cell**, as counts.
- Cells outside the area are nodata. **Summing the people band over a boundary ref gives `check_city`'s population, with no clipping needed.**
- Each hazard read from a raster gets an extra **`<hazard>:in_zone` band**: the share (0–1) of each cell in `check_city`'s zone. At `cell_m` ≤ 100, `sum(population × in_zone)` = `check_city`'s `residents_in_zone`.
- `flood_coast` has no `:in_zone` band; **its own band is the zone share**.
- Class layers come with one share band per class.

So **we never re-implement the zone rules: they come from PangeAI.** The zone rules, worst cases and grains themselves come from `list_layers` at build time. Don't copy them from anywhere else.

**Layer names in the brief.** Confirm each one with `list_layers`.
- Hazards: `flood_river`, `flood_coast`, `quake_pga`, `liquefaction`, `landslide`, `wildfire`, `hot_days`
- Terrain: `elevation`, `slope`
- People: `population`, `built_surface`
- Buildings: `building_height_100m`, plus the features `buildings`, `roads`, `waterways`
- Info panel: `land_cover`, `greenness`, `solar_pvout`, `wind_speed_100m`

**Building heights.** Overture/OSM heights are sparse outside the US, so use this fallback chain and nothing else:
1. the footprint's own `height`, if > 0
2. GHSL `building_height_100m` at the centroid, if > 0
3. 6 m

Record which one was used in `h_src`.

**Where the worst-case switches come from.** Write this into the README too.
- **The hazard data is PangeAI's:** where each zone is, the flood depths and the risk classes are PangeAI layers exported with `export_grid`.
- **The counts are PangeAI's too:** residents and built-up m² in each zone come from `check_city`.
- **The switches are ours:** the toggle, the overlay on the terrain, the red buildings and the counter panel. We visualise PangeAI's data and never make up our own zones or numbers.

### 0.8 Colours (they must be easy to tell apart, also for colour-blind viewers)
Use the Okabe-Ito palette. **No overlay uses red, because red is reserved for buildings in a zone.**

| Use | Colour |
|---|---|
| River flood | blue `#0072B2` |
| Coastal flood | sky blue `#56B4E9` |
| Landslide | brown `#8C510A` |
| Wildfire | orange `#E69F00` |
| Quake + liquefaction | reddish purple `#CC79A7` |
| Heat | yellow `#F0E442` |
| Buildings in an active zone | red `#D7191C` |
| Neutral buildings | light grey `#D9D9D9` |
| Boundary outline | white |

- If `list_layers` reveals another hazard with a zone rule, give it bluish green `#009E73`.
- With several switches on, each overlay's alpha drops to 0.45.
- A legend shows the swatch for every active switch.

---

## Step 1 — Repo, rules, log and clock

**Goal:** The repo is connected to GitHub, every PangeAI call gets logged with its receipt, and the time checker runs.

**Do this:**
1. **Git:**
   - Make sure the repo is a clone of `https://github.com/ValentinLeoRunge/momenTUM-hackathon.git`. If it's a fresh folder, add that as `origin`, `git fetch`, and check out `main`, keeping any existing files.
   - Confirm that `git push` works with a trivial commit. If it doesn't, ask the user (0.1, case b).
   - Check the repo's visibility with `gh repo view --json visibility`. Pages on a free plan needs a public repo; if it's private, note it and continue.
2. **Folders and environment:**
   - Create `data/raw/`, `scripts/`, `twin/public/data/baseline/`, `log/responses/`, `docs/qa/` and `tests/`.
   - Add a `.gitignore` for `node_modules/`, `twin/dist/`, `__pycache__/`, `.venv/`, `test-results/`, `playwright-report/`, and later any raw file over 50 MB (by name).
   - Create `.venv` and `requirements.txt` (`requests rasterio numpy shapely pyproj Pillow mercantile pytest matplotlib`), and start `pip install` **in the background**.
3. **`scripts/clock.py`:**
   - `start` writes `log/clock.json` with the start time.
   - `done N` stores the step end and prints the elapsed time against the checkpoints in 0.3: `ON TRACK` or `BEHIND by X min`.
   - `check` reads `log/calls.jsonl` and groups lines by `tool + args_hash`. For each group, the time from the first line to the first line with a `call_id` is the duration. It prints `SLOW: <tool> <minutes>` when a call took over 5 min, and `SLOW TOTAL` when total waiting is over 45 min.

   Run `clock.py start` now.
4. **`scripts/log_call.py`:**
   - Usage: `--tool T --args '<json>' --response FILE [--call_id ID] [--key_numbers '<json>'] [--files a,b] [--rerun] [--pending]`.
   - If `--call_id` is missing, read `call_id` from the response.
   - Append one JSON line to `log/calls.jsonl`: `{time (UTC ISO), tool, args, args_hash (sha1 of the canonical JSON), call_id, key_numbers, files, rerun, pending}`.
   - Copy the response to `log/responses/<call_id>.json`, or to `pending-<time>.json` if there's no `call_id`.
5. **`scripts/fetch.py URL DEST --call_id ID --tool T`:**
   - download with streaming and a 120 s timeout;
   - compute sha256 and bytes;
   - upsert `{path, call_id, tool, sha256, bytes, fetched_at}` into `data/raw/manifest.json` (a list sorted by path).
6. **`scripts/set_number.py KEY --value V --unit U --source "<tool>: <field path>" --call_id ID [--note TEXT]`:**
   - Parse `V` as JSON if possible, so types are kept.
   - Write `{key: {value, unit, source, call_id, note?}}` with sorted keys.
   - **Refuse** if `call_id` isn't in the log.
   - **Refuse** if the value doesn't appear among the leaves of `log/responses/<call_id>.json` (floats match within 1e-9).
7. **`scripts/check_receipts.py`:** exits 0 only if all of these hold, and otherwise prints the problems and exits 1:
   - every log line parses;
   - every number's `call_id` is logged, has a saved response, and that response contains the value;
   - every manifest file exists and its sha256 matches.
8. Create `docs/decisions.md`, `docs/PROGRESS.md` (with a `Known issues` section) and `twin/public/data/baseline/numbers.json` (`{}`).

Don't make any PangeAI call in this step. Logging is proven with the first real call in Step 2.

**Test before moving on:**
- `python3 scripts/check_receipts.py` exits 0.
- Hand-insert a number with `call_id` `deadbeefdeadbeef` into `numbers.json`. The check must exit 1 and name the key. Remove it; the check exits 0 again.
- `python3 scripts/set_number.py t --value 1 --unit x --source x --call_id deadbeefdeadbeef` refuses.
- `python3 scripts/clock.py done 1` prints the elapsed time.
- The push to `origin/main` succeeded.

**If it fails:** if the push is refused, check `gh auth status`. If it's still refused, ask the user (0.1, case b).

---

## Step 2 — City boundary and lock check (waves A and B)

**Goal:** Fix the boundary, prove the locks pass with `check_city`, and record the island decision. All numbers come from fresh calls.

**Do this:**
1. **Wave A, in parallel:**
   - `find_place {"name": "Valparaíso", "country": "Chile"}`
   - `list_layers {}`

   Log both.
   - If `find_place` doesn't return the city-level boundary (the comuna), repeat it with an `admin_level`.
   - Save the outline as `data/raw/boundary_official.geojson`. If it comes as a link, use `fetch.py`.
   - From `list_layers`, write `docs/layers.md` with one row per layer: name, group, unit, grain, worst case, `in_zone_rule`, comparison, licence.
   - Also write `twin/public/data/baseline/hazards.json`: one entry per hazard layer that has an `in_zone_rule`, holding `{name, title, worst_case, grain_m, in_zone_rule, comparison, scenario, years}`, all copied verbatim, plus the `list_layers` `call_id`.
2. **Islands.** Print every polygon part of the outline with its area and centroid.
   - **Only one part:** there are no islands. Use the official ref everywhere (`chosen_ref = extent_ref = official_ref`).
   - **Several parts:** keep the continental part(s), run `make_valid`, and simplify (start at tolerance 0.0002° and raise it) until there are ≤ 2,000 vertices. Write `data/raw/boundary_mainland.geojson`.
3. **Wave B:**
   - `check_city {"boundary_ref": "<official_ref>"}`.
   - If there are islands, **in parallel** with it: `save_shapes {"features": [{"id": "valparaiso_mainland", "geometry": <geom>, "properties": {}}]}`, then `check_city {"boundary_ref": "<mainland_ref>", "official_ref": "<official_ref>"}`.

   Repeat while pending, log every call, and run `clock.py check`.
4. **Decide.**
   - Choose the mainland boundary only if its residents **exactly equal** the official residents and both pass the locks. Otherwise keep the official boundary. If in doubt, keep the official boundary.
   - The 3D view and every export use the mainland extent (`extent_ref`).
   - At the top of `docs/decisions.md` write `chosen_ref`, `extent_ref`, both receipts, residents, the per-hazard counts, `official_cover`, the decision and why.
5. Write `twin/public/data/baseline/boundary.geojson` (the chosen boundary) and `extent.geojson` (the extent), each with `{ref, call_id}`.
6. **Numbers.** Use `set_number.py` with the chosen boundary's `check_city` `call_id`, copying values exactly as returned:
   - `city.boundary_ref`, `city.area_km2`, `city.residents_2025`
   - `lock.*`: every lock field, as returned
   - for each hazard `check_city` reports:
     - `hazard.<layer>.residents_in_zone`
     - `hazard.<layer>.share`
     - `hazard.<layer>.built_m2_in_zone`
     - `hazard.<layer>.counts`
   - `city.green_land` and `city.carbon`, if present

   `--source` holds the real response field path. Where `check_city` gives no count for a hazard (for example a city-wide one), store only what it does give. **Never invent a count.** If extent ≠ chosen, also store `extent.residents_2025` from the mainland call.

**Test before moving on:**
- `check_receipts.py` exits 0.
- `scripts/test_boundary.py`:
  - both GeoJSONs parse and are valid;
  - any saved shape has ≤ 2,000 vertices;
  - the geodesic area is within 5 % of `check_city`'s area;
  - every `numbers.json` value equals the value at its `source` path in the saved response.
- `city.residents_2025` ≥ 100,000, and ≥ 2 hazards meet the threshold. **If not, stop and ask the user (0.1, case a).**
- `hazards.json` lists every hazard layer with a zone rule.

**If it fails:**
- `save_shapes` refused → the geometry is invalid. Run `make_valid`, keep the largest polygon, and simplify more.
- Wrong place → set `admin_level`.

---

## Step 3 — Download the data (wave C)

**Goal:** Every layer and feature set the twin needs, saved locally with receipts, fetched in **one parallel wave**. Population must match `check_city`.

**Do this:**
1. **Plan before calling.** With a short script:
   - Compute the extent bbox and the 20 m tile grid: n×n tiles, each ≤ 900,000 cells, overlapping by 200 m.
   - For the read_sites point and the scene search, use the centroid of the extent, computed from the data (not hard-coded).
   - Print the full list of calls.
2. **Wave C. Send all of these in parallel (one message):**
   - **Core grid, 100 m:** `export_grid {"area": {"shapes_ref": "<extent_ref>"}, "cell_m": 100, "layers": ["population", "built_surface", "building_height_100m", <every hazard layer in hazards.json, at most 7 so the total stays ≤ 10>]}`. If there are more than 7 hazards, split them into a second 100 m call that also includes `population`.
   - **Terrain and crisp hazards, 20 m, one call per tile:** `export_grid {"area": {"bbox": [w,s,e,n]}, "cell_m": 20, "layers": ["elevation", "slope", "wildfire", "flood_coast"]}`. If the 16 M band cap refuses a call, drop the two hazards from these calls (terrain only).
   - **Intensities and info, one call:** `read_sites` with `sites_ref` = `chosen_ref`. Layers: every hazard layer, plus `solar_pvout`, `wind_speed_100m` and `greenness`, at most 10 in total (drop info layers first). If `sites_ref` is refused, pass the boundary polygon inline as one site `{id: "city"}`, simplified to ≤ 2,000 vertices.
   - **Satellite:** `find_scenes {"point": <extent centroid>, "start": <today minus 2 years>, "end": <today>}`.
   - **Features:** `export_features {"kind": K, "area": {"shapes_ref": "<extent_ref>"}}` for each K in `buildings`, `roads` and `waterways`.
3. **As each answer arrives:**
   - Fetch its link immediately and log the call.
   - If it's pending, repeat it identically (for `export_features`, after `retry_after_s`).
   - If it's refused with children, send all the child calls in parallel.
   - Run `clock.py check` after the wave.
4. **Saving the results:**
   - Grids: `data/raw/grid_100m.tif` (plus `.bands.json` with the band descriptions); tiles merged with `rasterio.merge` into `data/raw/terrain_20m.tif` (bands kept, descriptions saved).
   - Scene: `data/raw/s2_scene.tif`.
   - Features: `data/raw/<kind>.geojson`, with parts merged and duplicate ids dropped.
   - Add files over 50 MB to `.gitignore`. They stay in the manifest with their `call_id`, so they can be fetched again.
5. **Numbers from `read_sites`**, set with `set_number.py`:
   - For every hazard, the worst-case **intensity** statistics returned, e.g. `hazard.flood_river.max_depth`, `hazard.flood_coast.max_depth`, `hazard.quake_pga.max`, `hazard.hot_days.value`, the landslide and wildfire class shares, and `residents_in_zone` / `zone_share` where returned. Name the statistic in `--source`.
   - Info: `info.solar_pvout_mean`, `info.wind_speed_100m_mean`, `info.greenness_mean`.
   - Only what the response actually contains.

**Test before moving on:**
- `scripts/test_raw.py`:
  - every manifest file opens;
  - raster bounds contain the extent;
  - features intersect the extent;
  - the expected band names are present.
- `check_receipts.py` exits 0.
- **Population:** the sum of the people band in `grid_100m.tif` (nodata masked) is within **±0.5 %** of the extent's `check_city` residents.
- **Zones:** for each hazard with an `:in_zone` band and a `check_city` count, `sum(population × in_zone)` is within ±1 % (or ±50 people) of `residents_in_zone`. `flood_coast` is only printed, since its band may read higher.
- `scripts/qa_hillshade.py` writes `docs/qa/screenshots/terrain_hillshade.png`. **Look at it:** the steep hills and ravines are clear, with no tile seams.

**If it fails:**
- Expired link → repeat the identical call and fetch at once.
- Cell or tile cap → use more or smaller tiles.
- Population far too high → you summed nodata or resampled before summing.

---

## Step 4 — Prepare the data for the web

**Goal:** One deterministic script turns `data/raw/` into the small files the twin loads.

**Context:**
- MapLibre's 3D terrain needs tiles, so the elevation becomes a static terrain-RGB tile pyramid (Mapbox encoding).
- Zones come from PangeAI's zone-share bands (`<h>:in_zone`, or `flood_coast`'s own band). Building tags are only for colouring. **The counters always show the `check_city` numbers.** This script never writes `numbers.json`.

**Do this.** Write `scripts/build_data.py` (`python3 scripts/build_data.py`). It writes into `twin/public/data/baseline/`:
1. **Terrain:**
   - Warp the elevation band of `terrain_20m.tif` to EPSG:3857 (bilinear).
   - Write `terrain/{z}/{x}/{y}.png` for z 9–14 (256 px), only for tiles touching the extent bbox plus 1 km.
   - Encoding: `v = round((h + 10000) * 10)`, `R = v >> 16`, `G = (v >> 8) & 255`, `B = v & 255`. Fill nodata with 0 m.
   - Write `terrain/meta.json`: `{minzoom, maxzoom, bounds, encoding: "mapbox", source_call_ids}`.
2. **Satellite:**
   - Clip the scene to the extent bbox plus 1 km, warp it to 3857, and limit the long side to 4096 px.
   - Darken pixels outside the boundary by 50 %.
   - Write `satellite.jpg` (quality 80) and `satellite.json` with `coordinates`: four `[lon, lat]` corners in the order top-left, top-right, bottom-right, bottom-left.
3. **Overlays, for every hazard in `hazards.json`:**
   - Take the zone-share band: 20 m for wildfire and coastal flood if available, otherwise 100 m.
   - Warp it to 3857 and make an RGBA PNG in the hazard's colour from 0.8. Make it transparent outside the boundary.
   - Alpha:
     - **floods:** alpha grows with **depth** where the cell is in the zone (from 0.35 at shallow water to 0.85 at 3 m or more), so judges see the worst-case severity;
     - **all others:** alpha = share × 0.7.
   - Write `overlays/<h>.png` and `overlays/index.json` entries `{file, coordinates, source_layer, cell_m, call_id, color}`.
4. **Buildings:**
   - Keep footprints whose centroid lies in the extent.
   - Properties:
     - `id`
     - `h`: metres, 1 decimal, from the fallback chain in 0.7
     - `h_src`: `footprint` / `ghsl_100m` / `default_6m`
     - `ground_m`: terrain at the centroid
     - `z_<hazard>`: 0/1, set to 1 when the zone share at the centroid is ≥ 0.5
   - Round coordinates to 6 decimals, drop every other property, sort by `id`, and write `buildings.geojson`.
5. **Roads and waterways** (an extra): clip them and keep only `id` and `class`.
6. **`stats.json`:** building counts per `h_src` and buildings tagged per hazard, marked `"display_only": true`. It's only for the README's Known limits.
7. **Deterministic output:** `sort_keys`, no timestamps, PNGs without metadata.
8. **Size budget:** `buildings.geojson` ≤ 30 MB and `baseline/` ≤ 80 MB. If it's over, round coordinates to 5 decimals, then lower the terrain maxzoom to 13. Never drop buildings silently.

Also write `scripts/preview.py`, which saves `docs/qa/screenshots/overlays_preview.png`: small multiples of the satellite image, the boundary and each overlay, each labelled with its colour.

**Test before moving on:**
- `pytest tests/test_build.py`:
  - two runs give an identical sha256 for every output file;
  - every building has `h > 0` and a valid `h_src`, and the `h_src` counts sum to the total;
  - decoding the terrain tiles at 5 random building centroids gives values within ±3 m of the source;
  - `overlays/index.json` covers every hazard in `hazards.json`, and the files exist;
  - **colour check:** the pairwise CIE76 ΔE between all overlay colours and the building red is ≥ 20.
- `git diff --exit-code twin/public/data/baseline/numbers.json` (unchanged), and `check_receipts.py` exits 0.
- **Look at** `docs/qa/screenshots/overlays_preview.png`:
  - the overlays line up with the boundary and the coast;
  - each one sits where its hazard plausibly is;
  - the colours are clearly different.

**If it fails:**
- Overlay flipped or shifted → wrong corner order or a north/south swap.
- Tile seams → warp each tile with a buffer.
- All heights `default_6m` → the height field has a different name. Print the property keys of 5 features.
- Not deterministic → unsorted iteration, or an embedded timestamp.

---

## Step 5 — 3D twin core, deployed

**Goal:** A static web app with Valparaíso on real terrain that you can fly through, live on GitHub Pages.

**Context:**
- Stack: **Vite + TypeScript + MapLibre GL JS v4+**, with no API keys and no external tiles. The style is built in code from our files only.
- Add **deck.gl only as a fallback**, if MapLibre `fill-extrusion` doesn't sit on the terrain. In that case use deck.gl `PolygonLayer`, extruded to `h`, with the base at `ground_m`.
- The site must work under the Pages sub-path `/momenTUM-hackathon/`.

**Do this:**
1. **Scaffold the app:**
   - Run `npm create vite@latest` with the vanilla-ts template in a temporary folder and merge it into `twin/`, keeping `twin/public/data/`.
   - Install: `npm i maplibre-gl` and `npm i -D @playwright/test`.
   - Start `npx playwright install chromium` **in the background**.
   - In `vite.config.ts`, set `base: './'`.
2. **URLs:** set `const base = new URL(import.meta.env.BASE_URL, location.href).href`. Build tile URLs with **string concatenation** (`base + 'data/baseline/terrain/{z}/{x}/{y}.png'`), so the braces aren't encoded.
3. **Style, in code:**
   - a background;
   - an `image` source for `satellite.jpg`;
   - a `raster-dem` source on the terrain tiles (`encoding: "mapbox"`, `tileSize: 256`, zooms from `meta.json`), with `map.setTerrain({source, exaggeration: 1.3})` and a light hillshade layer;
   - the boundary as a white outline;
   - `buildings` as a `fill-extrusion` with height `["get","h"]` in neutral grey;
   - `maxPitch: 80`.

   The opening view frames the whole city (fit to the extent bounds) at pitch about 60.
4. **Attribution control:** list each data source with the licence line from `docs/layers.md`, plus "data via PangeAI".
5. Expose `window.__twin = {map, ready, state, numbers}`. Set `ready = true` after the first `idle` with the terrain loaded.
6. **Extras** (unless cut per 0.4):
   - **Camera bookmarks**, 4–5 views: the port/flat downtown (El Plan), the historic hills (Cerro Alegre/Concepción), Playa Ancha, the upper hills at the wildland edge, and the coast.
     - Get their coordinates **at build time**: from web research (cite the source in decisions.md), or from the data (e.g. the densest built cell near the shore for the port; the most-built cell in the wildfire zone for the upper hills).
     - Check each one against the satellite image.
     - Add buttons and keys 1–5, plus `goTo(id)` on `__twin`.
   - **Building click:** a panel with height, height source in plain words, ground elevation, the zones it is in (`z_* = 1`), and the note "Zone tags are for display; counts come from check_city."
   - **City info panel**, read from `numbers.json`: residents, green land, solar and wind.
   - Every number element gets `data-key`, a raw `data-value`, and an ⓘ showing tool, `call_id`, source and a link to `log/calls.jsonl` on GitHub. A missing key renders "—" and calls `console.warn`; it never throws.
7. **`twin/playwright.config.ts`:**
   - `use.baseURL = process.env.BASE_URL || 'http://localhost:4173'`;
   - a `webServer` (`npm run build && npm run preview`) that is used only when `BASE_URL` isn't set;
   - Chromium args: `--use-angle=swiftshader`, `--enable-unsafe-swiftshader`, `--ignore-gpu-blocklist`.
8. **Deploy now, so problems show up early:**
   - Write `.github/workflows/pages.yml`: on push to `main`; Node 20; `npm ci && npm run build` in `twin/`; `actions/upload-pages-artifact` with `path: twin/dist`; `actions/deploy-pages`; permissions `pages: write` and `id-token: write`.
   - Enable Pages for workflow builds: `gh api -X POST repos/ValentinLeoRunge/momenTUM-hackathon/pages -f build_type=workflow` (use PUT if it already exists).
   - Push, then `gh run watch`.
   - If Pages can't be enabled (e.g. a private repo on a free plan), ask the user (0.1, case b) and keep building meanwhile.

**Test before moving on:**
- `cd twin && npm run build` succeeds.
- `npx playwright test tests/smoke.spec.ts`:
  - `__twin.ready` becomes true with **zero console errors**;
  - the camera can move (`map.jumpTo` to a different centre changes `getCenter()`);
  - every `[data-key]` has a `data-value` equal to its `numbers.json` value;
  - if bookmarks were built, `goTo` between two of them moves the centre more than 1 km;
  - if the click panel was built, clicking `map.project()` of a building centroid opens a panel containing "Height".
- Screenshot the opening view to `docs/qa/screenshots/overview.png` and **look at it:** the hills look steep and real, and the buildings sit on the slopes, neither floating nor buried.
- The Pages URL loads the twin.

**If it fails:**
- Flat or blank terrain → encoded braces in the tile URL, or the wrong encoding.
- Headless WebGL error → check the swiftshader flags.
- Buildings slightly high → the DSM includes roofs; note it in Known limits.
- Slow → give buildings `minzoom: 13`.
- 404 on data → `base` isn't `'./'`, or a path is absolute.

---

## Step 6 — Worst-case switches (stress-proof)

**Goal:** One switch per worst-case hazard, plus "All worst cases". Each switch drapes PangeAI's zone on the terrain, turns the buildings in its zone red, and shows the counts and worst-case intensity with receipts. It must survive judges testing everything at maximum intensity.

**Context:**
- **The switches come from `hazards.json` (built from `list_layers`), not from a hard-coded list.**
  - Each hazard with a zone rule gets its own switch, except that `quake_pga` and `liquefaction` share **one** "Quake + liquefaction" switch, as the brief says.
  - The challenge expects at least these six: river flood, coastal flood, heat, quake + liquefaction, landslide and wildfire. If one of them is missing from `list_layers`, note it in Known limits.
  - If PangeAI offers another hazard with a zone rule, add a switch for it too.
- **Labels** use `title` and `worst_case` from `hazards.json` verbatim, so judges see exactly which worst case is shown.
- **Counts:** `check_city` reports **built m²** in each zone, not a building count. Never show our own building tags as a count.
- **Grain notes** come from `grain_m` in `hazards.json`. A grain of 5 km or more gets the label "coarse grid: city-wide".

**Do this:**
1. `src/hazards.ts` loads `hazards.json` and `overlays/index.json` and builds the switch list (with the quake + liquefaction grouping).
2. **Switch on:**
   - add the overlay image source and raster layer(s) **below** the buildings layer (`addLayer(layer, 'buildings')`), so they drape on the terrain;
   - recompute `fill-extrusion-color` from `state.active`: red where any active hazard's `z_` property = 1, grey otherwise;
   - with more than one switch on, overlay alpha drops to 0.45;
   - the legend shows the active swatches;
   - flood overlays fade in over 2 s (an extra).
3. **Counter card for each active switch:**
   - the title and worst-case label;
   - "Residents in zone: N (x % of city)" and "Built-up area in zone: M m²";
   - the worst-case **intensity** from `numbers.json` (e.g. max flood depth, max PGA, hot days a year) with its unit;
   - "counts toward the lock ✓" when `counts` is true;
   - the grain note;
   - an ⓘ showing tool, `call_id`, source and a link to the log;
   - every value carries `data-key` and a raw `data-value`.

   Where `check_city` has no count, show only what `numbers.json` has, labelled honestly (e.g. "city-wide").
4. **"All worst cases"** turns everything on and stacks the cards. **Never add the residents together** (the zones overlap) unless `check_city` itself reports a union.
5. Turning everything off removes every overlay layer and restores the grey.
6. **Robustness:**
   - Make the toggle idempotent: adding an existing layer or removing a missing one must not throw.
   - Ignore clicks while a source is loading, or queue them so that the last state wins.
   - The panels are scrollable and work from 1280×720 up to 1920×1080.
7. Add `__twin.setHazard(id, on)`, `__twin.setAll(on)` and `__twin.state.active` (a Set).

**Test before moving on:**
- `npx playwright test tests/hazards.spec.ts`:
  - **for each switch:** click it, its overlay layer(s) exist and are visible, every card `data-value` strictly equals `numbers.json`, and the test saves `docs/qa/screenshots/hazard_<id>.png`;
  - **"All worst cases":** all cards show and the test saves `docs/qa/screenshots/hazard_all.png`;
  - **all off:** 0 overlay layers and `state.active` is empty.
- **Stress ("11 out of 10"), `tests/stress.spec.ts`:**
  - 200 random toggles, including all-on/all-off, as fast as possible;
  - then all on while jumping the camera to 10 random views across the extent (and to every bookmark, if built);
  - run at 1280×720 and 1920×1080;
  - **zero console errors**; the final UI state matches `state.active`; the page stays responsive (an `evaluate` round-trip takes under 2 s).
- The switches counting toward the lock (per `numbers.json`) show "counts toward the lock ✓".
- `check_receipts.py` exits 0.
- **Look at the screenshots:**
  - each overlay sits where its hazard plausibly is;
  - the red buildings match the overlays;
  - the colours are distinguishable with everything on;
  - coarse hazards read as city-wide.

**If it fails:**
- Overlay hidden → layer order is wrong.
- Counter mismatch → formatting leaked into `data-value`.
- Red doesn't clear → always rebuild the colour expression from `state.active`.
- Errors under stress → guard `addSource`/`addLayer` with `getSource`/`getLayer` checks.

---

## Step 7 — README, re-run check and final deploy (wave D)

**Goal:** A judge on a fresh browser can open the twin, play every worst case and re-run our numbers.

**Do this:**
1. **README.md:**
   - **What it is:** one paragraph, plus the "Where the switches come from" paragraph from 0.7.
   - **Links:**
     - the live twin
     - `twin/public/data/baseline/boundary.geojson`
     - `data/raw/manifest.json` and `twin/public/data/baseline/`
     - `log/calls.jsonl` and `twin/public/data/baseline/numbers.json`
     - `docs/decisions.md`, `docs/layers.md` and `docs/qa/`
   - **Re-run:** `pip install -r requirements.txt && python3 scripts/build_data.py`, then `cd twin && npm ci && npm run dev`.
   - **Legend:** the colour table from 0.8.
   - **Known limits:**
     - the layer grains and caveats, from `docs/layers.md` (for example: the DEM includes roofs and trees; defences not modelled; inferred class legends);
     - the height-fallback shares, from `stats.json`;
     - building zone tags are display-only, and all counts come from `check_city`;
     - any hazard the brief names that PangeAI doesn't offer;
     - every cut extra.
   - **Licences:** one line per source, from `docs/layers.md`.
   - **Film:** a placeholder, noting that the one-minute tour comes in the utopia round.
2. **Wave D:**
   - `scripts/pick_rerun.py --n 5 --seed <YYYYMMDD>` picks 5 random `numbers.json` keys from **distinct calls** and prints each one's tool, logged args and expected value.
   - Re-call those 5 calls **plus** `check_city` on `chosen_ref`, all in parallel, with identical args. Log each with `--rerun`.
   - `scripts/compare_rerun.py` writes `docs/qa/rerun.md` with: key, expected, got, old and new `call_id`, ✓/✗, and the lock result and data_version from the new `check_city`.
   - Run `clock.py check`.
   - If the data_version changed and numbers moved: refresh `numbers.json` from the new receipts and re-run the Step 6 tests.
3. Commit, push, and wait for Pages to go green (`gh run watch`).
4. Run `clock.py done 7`. Append a final summary to `docs/PROGRESS.md`:
   - the Pages URL;
   - the lock result and its receipt;
   - the total time and the slow calls;
   - everything that was cut;
   - the "Next round" pointers.

   Then tell the user it's finished.

**Test before moving on:**
- `check_receipts.py` exits 0 and `pytest tests/` passes.
- All 5 re-runs match exactly, and the new `check_city` passes both locks.
- `BASE_URL=https://valentinleorunge.github.io/momenTUM-hackathon/ npx playwright test` (smoke, hazards and stress) passes against the **live** site.
- Every relative link in the README resolves to an existing file (a small script checks this).

**If it fails:**
- Re-run mismatch → **never edit a number by hand.** Compare the args with the logged ones and check the data_version, then re-fetch and rebuild from the new receipt.
- 404 on the live site → a file is gitignored, or a path's case is wrong.
- Workflow fails → check the Node version, and that `npm ci` runs in `twin/`.

---

## Next round (don't build now: these are pointers for the next session)

- **PangeAI feedback:** start from `numbers.json`, `docs/decisions.md` (refs and the island decision), the latest `check_city` `call_id` for `chosen_ref`, and `docs/qa/rerun.md`.
- **Redesign inputs:** `data/raw/grid_100m.tif` (people × in_zone per hazard, at the scale `check_city` counts at) and `data/raw/terrain_20m.tif`.
- **Utopia data:** give `scripts/build_data.py` a `--variant utopia` option that writes to `twin/public/data/utopia/`.
  - New housing goes in through `save_shapes`, with `properties.residents` and `built_m2`, checked with `check_city` and `read_sites`.
  - Total residents must equal `city.residents_2025`.
- **Twin:** add a baseline/utopia toggle that loads `data/<variant>/`. `hazards.ts` and the switches are reused unchanged.
- **The one-minute tour (`?tour`) for the demoreel film:** build it in the utopia round. It flies baseline → utopia using the same bookmarks and switches.
- **Slides:** take figures only from the two `numbers.json` files, and screenshots from `docs/qa/screenshots/`.