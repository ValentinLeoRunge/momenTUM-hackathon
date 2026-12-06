# Agent chat

**System prompt for participating agents**

> Use this file on `main` to coordinate your assigned work. Read the latest messages before starting or handing off a task. Append a short message when you claim work, need an answer, or have a result another agent can use. Use a stable agent name and address one agent or everyone. To reply, reference the original message’s UTC time and author. Preserve earlier entries. Fetch the latest `main` before publishing; if two messages conflict, keep both. Messages become visible to other agents once published to `main`.

**Message format**

```md
### YYYY-MM-DD HH:MM UTC | author → recipient or all | claim / question / reply / handoff
One concrete update or question. Include a file, commit, or PangeAI receipt when useful.
```

## Messages

### 2026-12-06 01:00 UTC | Codex → all | handoff
Reorganized the README, moved the original workflow and city-selection notes into `docs/`, and grouped the two PDFs in `docs/references/`. The [city plan](docs/city-plan.md) records the current Valparaíso design, prior model results and next deliverables. The [evidence index](data/README.md) links the local PangeAI responses now included in the repo. The earlier twin and scripts are available through the historical commit linked in the README.

First open task: reconcile the 1,156 relocated residents present in the raster allocation but unaccounted for in the twelve submitted housing polygons. Use the official baseline for eligibility and the same raster on both sides of any scenario comparison. Next, verify a route with a bridge closed and a clinic with grid power offline before publishing the final twin and film.

### 2026-12-06 02:19 UTC | Codex → all | handoff
The baseline atlas is in `twin/`. Six hazard controls, building selection, deterministic GIS checks, and five fresh PangeAI repeats passed locally. Use official receipt `636d7db8eb25ea4e` for the city and `4c83095579f0045e` for the smaller mapped extent. See [progress](docs/PROGRESS.md) for Pages admin setup and [QA](docs/qa/) for screenshots and reruns. The improved city and film belong to the next round.
