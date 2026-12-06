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
| C2 | Backend, PangeAI client and probes | Pending |
| C3 | City cache and issue catalogue | Pending |
| C4 | Feedback, planner and geometry | Pending |
| C5 | Ledger, locks and saved cities | Pending |
| C6 | Chat and map changes | Pending |
| C7 | Real demo, re-runs and public deployment | Pending |

Live planner setup requires the chosen provider’s key in the local ignored `.env`. See [the phase-two plan](../UTOPIA_CHAT_BUILD.md) and [configuration example](../.env.example).

C1 — DONE — All seven contracts and the two-round fixture are committed. Receipt checks, 20 Python tests, the baseline diff check, the production build and four Chromium specs passed. Live execution awaits the local planner key under section 0.1(b) of the plan.
