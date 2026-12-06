# Baseline twin progress

| Step | Status | Evidence |
|---|---|---|
| 1. Repository, log and clock | DONE | Main pushes, receipt checker and rejection checks pass |
| 2. Boundary and lock | DONE with preview exception | [Decision](decisions.md). Official receipt `636d7db8eb25ea4e` passes both locks |
| 3. Raw data | DONE | [Manifest](../data/raw/manifest.json). The population and seven exposure totals reconcile against mainland check_city |
| 4. Web assets | DONE with size exception | Deterministic regeneration, heights, terrain decoding, colours and overlay coverage pass |
| 5. Terrain, buildings and deployment | Local implementation verified, Pages blocked | [Overview](qa/screenshots/overview.png). GitHub builds and uploads the artifact |
| 6. Hazard switches | DONE | Six controls, building selection, receipts, all-on/off and two viewport stress tests pass |
| 7. Re-runs and live verification | Re-runs verified, public URL pending | [Five exact repeats and the official lock repeat](qa/rerun.md) |

## Known issues

- The private repository's current collaborator can push code but cannot change Pages settings. Enabling workflow-based Pages through the API returned HTTP 404. An administrator must select GitHub Actions under Settings → Pages, then run the publish workflow. The expected destination is https://valentinleorunge.github.io/momenTUM-hackathon/. The live URL test remains pending.
- The display preview covers only part of the official city. The official preview area differs from the official area by more than the 5% QA threshold. The mainland geometry matches its own saved shape area. All official exposure counters use the complete official ref.
- Uncompressed building geometry exceeds the 30 MB target. The identical compressed transfer is 4.96 MB. All roads, waterways, four camera bookmarks, building selection, city indicators, flood fade and 20 m wildfire/coastal overlays are included. Bookmarks use data-derived labels. Coastal opacity uses zone share because the export provides no depth.
- Time to completed local verification was approximately 11 minutes. No slow-call warning was emitted. Steps 5 and 7 await public deployment.

## Next round

Keep the official population housed. Add the utopia variant, compare like-for-like hazard exposure, and record the before-and-after tour.

A separate Chromium smoke run also passed at the Pages subpath `/momenTUM-hackathon/` on a plain local static server, including building selection and hillside exposure. [GitHub deployment run](https://github.com/ValentinLeoRunge/momenTUM-hackathon/actions/runs/47597670015).

## Phase two · Utopia chat

| Phase | Deliverable | Status |
|---|---|---|
| C1 | Contracts, fixtures and regression checks | DONE |
| C2 | Backend, PangeAI client and probes | Client and probe receipts available; phase closeout pending |
| C3 | City cache and issue catalogue | DONE |
| C4 | Feedback, planner and geometry | DONE |
| C5 | Ledger, locks and saved cities | DONE |
| C6 | Chat and map changes | DONE |
| C7 | Real demo, re-runs and public deployment | Demo verified and pushed. Pages blocked |

Live planner setup requires the chosen provider’s key in the local ignored `.env`. See [the phase-two plan](../UTOPIA_CHAT_BUILD.md) and [configuration example](../.env.example).

C1 — DONE — All seven contracts and the two-round fixture are committed. Receipt checks, 20 Python tests, the baseline diff check, the production build and four Chromium specs passed. Live execution awaits the local planner key under section 0.1(b) of the plan.

C3 — DONE — Both page series cover all 199 blocks. The largest absolute difference from official counting-hazard exposure is 0.0022%. Fifteen suggested housing sites provide design capacity for 9,456 additional residents. The optional analyst brief awaits area approval. Receipt, Python, baseline, production build and all four Chromium checks passed. [Consistency](qa/feedback_consistency.md) · [Hotspots](qa/screenshots/feedback_hotspots.png) · [Site rules](qa/site_rules.md).

C4 — DONE — Round feedback, analyst timeouts and late results, proposal repairs, geometry resolution and allocation passed fixture checks. The real wildfire request produced two locally valid design measures in 8.177 seconds. The planner log retains the initial unsupported-temperature error and successful retry. The final regression passed 51 Python and four Chromium tests, including the production build and baseline integrity check. [Planner evidence](../log/planner.jsonl).

C5 — DONE — Fixture rounds verified all seven locks, the PangeAI append chain and final readback, the ledger audit, Undo, and saved-city round trips. Deterministic variant assets and the original baseline passed their checks. The regression gate passed 68 Python tests, the production build and four Chromium tests. [Inspected preview](qa/screenshots/utopia_preview.png) · [C5 decisions and limits](decisions.md#c5-grading-and-storage).

C6 — DONE — Live chat and saved replay share the same change cards, 3D markers and receipt disclosures. The regression gate passed 68 Python tests, the production build and nine Chromium tests. Live chat used recorded fixtures, including a late analyst answer and a rejected round. Both desktop stress scenarios passed. [Chat](qa/screenshots/chat_thread.png) · [Markers](qa/screenshots/utopia_markers.png) · [Popup](qa/screenshots/marker_popup.png) · [All hazards](qa/screenshots/utopia_all_hazards.png).

## C7 live demo and deployment

Four of six live requests passed all seven locks. The quake request and the first solar request were rejected. The repaired solar request passed after the site screening added an interior setback.

| Round | Change | PangeAI state ref | Save receipt | Grading receipts | Locks |
|---|---|---|---|---|---|
| 1 | Wildfire relocation | `3b908ce3f9154108` | `a5921b1a9b6b37b9` | `31fcb3dadc191732`, `b13ae4d0aef5548b` | [7 passed](https://github.com/ValentinLeoRunge/momenTUM-hackathon/blob/44840b4f6ff7c1a0ee8b084656014a1d461cdf7f/twin/public/data/utopias/demo/rounds/1/reasoning.json) |
| 2 | Hillside escape routes | `77671e9e8f8163e4` | `2b7c0a5cc850f62d` | Design only | [7 passed](https://github.com/ValentinLeoRunge/momenTUM-hackathon/blob/44840b4f6ff7c1a0ee8b084656014a1d461cdf7f/twin/public/data/utopias/demo/rounds/2/reasoning.json) |
| 3 | Green conversion | `95e57151dee0ec30` | `c50a44f79054a29a` | `52fa93b53b0f386f`, `80f4cfc7ab6e7cf7` | [7 passed](https://github.com/ValentinLeoRunge/momenTUM-hackathon/blob/44840b4f6ff7c1a0ee8b084656014a1d461cdf7f/twin/public/data/utopias/demo/rounds/3/reasoning.json) |
| 4 | Solar siting | `368a6db92de5190c` | `e5273c424145dee0` | `12e0a119e33a9874`, `aee30eaa4d1a6c95` | [7 passed](https://github.com/ValentinLeoRunge/momenTUM-hackathon/blob/44840b4f6ff7c1a0ee8b084656014a1d461cdf7f/twin/public/data/utopias/demo/rounds/4/reasoning.json) |

| Metric | Original | Demo |
|---|---:|---:|
| River flood residents in zone | 101.973 | 979.562 |
| Coastal flood residents in zone | 294.223 | 294.223 |
| Shaking residents in zone | 264,361.627 | 264,361.627 |
| Liquefaction residents in zone | 0.000 | 0.000 |
| Landslide residents in zone | 140,655.288 | 135,297.913 |
| Wildfire residents in zone | 193,466.702 | 188,109.327 |
| Extreme heat residents in zone | 0.000 | 0.000 |
| Official residents | 264,392.569 | 264,392.569 |
| Converted green area (m²) | 0.000 | 284,209.006 |
| Solar siting area (m²) | 0.000 | 66,693.041 |
| Solar yield (kWh/kWp/day, original city mean and demo site mean) | 4.595 | 4.696 |

The ledger retained the official population. River-flood exposure increased by about 878 residents and remained below the counting threshold. The new housing retains the accepted regional shaking exposure.

The fixture demo built successfully and was removed from its isolated index. All 68 Python tests, ten Chromium tests, receipt and ledger checks, baseline byte comparison, and README links passed. Static replay opened the real demo by default.

All ten independent values matched at data version `2026-12-02b`. The final readback `87cacb2deb5030a4` echoed all seven features and 5,357.375333528701 assigned housing residents. [Run report](qa/demo_run.md) · [Receipt audit](qa/rerun_utopia.md)

C7 took 15.7 minutes. Completed phase intervals in the timing log total 143.7 minutes, with C6 the longest at 72.3 minutes. The live requests totaled 275.80 seconds. The slowest toolkit activities were the refused analyst follow-up at 26.00 seconds and two site reads at 11.04 seconds each. Relay time is included. [Timing log](../log/timing.jsonl)

Analyst follow-ups awaited an earlier approval. The interface uses polling and direct map updates. Build animation and historical scrubbing remain optional follow-ups.

GitHub Actions built and uploaded the artifact for `44840b4`. The deployment step and the attempt to enable workflow-based Pages returned HTTP 404. The public endpoint also returned 404, leaving hosted browser verification pending. [Workflow run](https://github.com/ValentinLeoRunge/momenTUM-hackathon/actions/runs/47619627515) · [Expected Pages URL](https://valentinleorunge.github.io/momenTUM-hackathon/)

### Next round

Enable GitHub Actions as the Pages source with repository settings access. Run the publish workflow and verify the hosted replay. Use the saved comparison for the before-and-after tour.
