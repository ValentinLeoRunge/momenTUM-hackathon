# Baseline twin progress

| Step | Status | Evidence |
|---|---|---|
| 1. Repository, log and clock | DONE | Main pushes, receipt checker and rejection checks pass |
| 2. Boundary and lock | DONE with preview exception | [Decision](decisions.md). Official receipt `636d7db8eb25ea4e` passes both locks |
| 3. Raw data | DONE | [Manifest](../data/raw/manifest.json). The population and seven exposure totals reconcile against mainland check_city |
| 4. Web assets | DONE with size exception | Deterministic regeneration, heights, terrain decoding, colours and overlay coverage pass |
| 5. Terrain, buildings and deployment | Local implementation verified, Pages blocked | [Overview](qa/overview.png). GitHub builds and uploads the artifact |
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
| C7 | Real demo, re-runs and public deployment | Pending |

Live planner setup requires the chosen provider’s key in the local ignored `.env`. See [the phase-two plan](../UTOPIA_CHAT_BUILD.md) and [configuration example](../.env.example).

C1 — DONE — All seven contracts and the two-round fixture are committed. Receipt checks, 20 Python tests, the baseline diff check, the production build and four Chromium specs passed. Live execution awaits the local planner key under section 0.1(b) of the plan.

C3 — DONE — Both page series cover all 199 blocks. The largest absolute difference from official counting-hazard exposure is 0.0022%. Fifteen suggested housing sites provide design capacity for 9,456 additional residents. The optional analyst brief awaits area approval. Receipt, Python, baseline, production build and all four Chromium checks passed. [Consistency](qa/feedback_consistency.md) · [Hotspots](qa/feedback_hotspots.png) · [Site rules](qa/site_rules.md).

C4 — DONE — Round feedback, analyst timeouts and late results, proposal repairs, geometry resolution and allocation passed fixture checks. The real wildfire request produced two locally valid design measures in 8.177 seconds. The planner log retains the initial unsupported-temperature error and successful retry. The final regression passed 51 Python and four Chromium tests, including the production build and baseline integrity check. [Planner evidence](../log/planner.jsonl).

C5 — DONE — Fixture rounds verified all seven locks, the PangeAI append chain and final readback, the ledger audit, Undo, and saved-city round trips. Deterministic variant assets and the original baseline passed their checks. The regression gate passed 68 Python tests, the production build and four Chromium tests. [Inspected preview](qa/utopia_preview.png) · [C5 decisions and limits](decisions.md#c5-grading-and-storage).

C6 — DONE — Live chat and saved replay share the same change cards, 3D markers and receipt disclosures. The regression gate passed 68 Python tests, the production build and nine Chromium tests. Live chat used recorded fixtures, including a late analyst answer and a rejected round. Both desktop stress scenarios passed. [Chat](qa/chat_thread.png) · [Markers](qa/utopia_markers.png) · [Popup](qa/marker_popup.png) · [All hazards](qa/utopia_all_hazards.png).
