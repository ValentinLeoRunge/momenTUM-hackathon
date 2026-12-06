# Storyboard · MetroMind

For recording the current design, use the [40-second walkthrough of the running twin](tech-demo.html) and [recording instructions](TECH_DEMO.md). The material below is the earlier draft for live narration and includes prototype results.

Draft for the one-minute film (demoreel, 1920×1080) and the three-minute live flythrough at judging. Every caption below uses a number from our receipts. The table at the end gives each number's source.

## What should stick

The brief calls it "SimCity, except the planet has a veto." **Our twin is the only place where you can watch the veto happen.** You redesign Valparaíso in plain words. Claude designs the change. The PangeAI toolkit grades it, and the round is accepted or rejected.

Build every shot around three ideas:

1. **Ask in words, watch the city change.** A chat request becomes white housing blocks on the hills, cleared slopes and new parks.
2. **The Earth says no.** Two of our six demo requests were rejected by the locks. We show one rejection on screen instead of hiding it.
3. **Every number opens to its receipt, including the bad ones.** The film states what got worse (river flood +878) and what cannot be fixed (quake shaking reaches almost everyone).

**One-sentence pitch** (demoreel asks for it): *Redesign Valparaíso by chat, and let the planet's own data accept or reject every change.*

## Film · 60 seconds

demoreel adds the PangeAI intro, team card and outro. That leaves about 45 seconds for our footage, so each shot shows one idea.

| # | Time | Shot (what the recorder does) | Caption | Score area |
|---|---|---|---|---|
| 0 | 0:00–0:05 | PangeAI intro (demoreel) | — | — |
| 1 | 0:05–0:11 | **Overview** bookmark, satellite and 3D terrain, slow orbit over the hills to the port. Nothing switched on. | **Valparaíso, Chile. 264,393 people on hills above the Pacific.** | Flair |
| 2 | 0:11–0:17 | Click **Wildfire**. The hills turn orange and the exposed buildings turn red. Cut to the **Wildland edge** bookmark. | **The Earth's turn: 193,467 of them live where wildfire meets homes.** | Hazard-proof |
| 3 | 0:17–0:21 | Add **Landslide**. Show the landslide card counter. | **140,655 live on ground that can slide.** | Hazard-proof |
| 4 | 0:21–0:28 | Open **City chat** with Safety and Wildfire selected. Type *"Protect exposed families and give them safer routes to shelter."* Send it. Show the progress stages, then **Round accepted**. White housing blocks rise and change markers appear. | **Ask in plain words. Claude plans it. PangeAI grades it.** | Smart · Flair |
| 5 | 0:28–0:34 | **The veto.** Send *"Put solar where it works best without taking safe housing land."* The thread shows **Round rejected** with the failed lock (`inside`: site outside the boundary). | **The planet has a veto. It rejected 2 of our 6 requests.** | Flair (memorable) |
| 6 | 0:34–0:39 | Click a housing marker. Open the popup, then the ⓘ showing a receipt ID. | **Every number opens to its receipt.** | Smart |
| 7 | 0:39–0:45 | With Wildfire on, switch **Original → Utopia**. The red buildings on the cleared slopes disappear and the new parks turn green. | **5,357 fewer people in the wildfire and landslide zones. Everyone stays.** | Hazard-proof · Sustainable |
| 8 | 0:45–0:50 | Fly to the green parks and the yellow solar outline. | **28 ha of new parks. Solar on above-average sun.** | Sustainable |
| 9 | 0:50–0:54 | Click **All worst cases**. Hold on the Utopia with everything on. | **Quake shaking still reaches nearly everyone. We say so.** | Honesty (fits "be ready to say why") |
| 10 | 0:54–1:00 | Team card and PangeAI outro (demoreel) | — | — |

**Pacing.** Shot 5 is the moment people should repeat afterwards. If the cut runs long, shorten shots 3 and 8 first and keep shots 4–5 together.

**Music.** demoreel needs a track of 60 seconds or longer, and we supply it. Choose one with a clear drop around 0:28 for the rejection.

## Live flythrough · 3 minutes

Judges watch this live, so it can go deeper. It has to end with the worst cases on.

| Time | Beat | What to do and say |
|---|---|---|
| 0:00–0:20 | City | **Overview**. "Valparaíso: 264,393 residents. The official comuna passes both locks, with three qualifying hazards." Point out the white outline as the rendered mainland area. |
| 0:20–0:55 | The Earth's turn, today | Switch on each hazard one at a time: Wildfire (193,467), Landslide (140,655), Quake. Click one red building for its elevation, height source and hazard tags. "These are PangeAI's worst-case layers. We render them and leave them unchanged." |
| 0:55–1:35 | Redesign by chat | Open the replay thread for round 1. Show the toolkit feedback, the planner's reasoning and the locks that passed: `everyone_stays` with 5,357 moved and 5,357 placed, plus `no_worse` and `goal_met`. Then round 2, the single road out: "A design measure. PangeAI can't model a road's effect, so the badge says it changes no counts." |
| 1:35–2:00 | The veto | Explain the rejected rounds. The quake request found no measurable local reduction, and the first solar site failed the boundary check. "We don't overrule the yardstick. We rewrote the request." Then show round 4, the accepted solar array, with mean PV output 4.70 against a city mean of 4.59 kWh/kWp per day. |
| 2:00–2:30 | Receipts | Open a marker popup, then an ⓘ showing the receipt ID. Mention `log/calls.jsonl`, `check_receipts.py` and `check_ledger.py`. Every utopia number is either toolkit, ledger arithmetic or a labelled design input. |
| 2:30–3:00 | Finale | **Original ↔ Utopia** with Wildfire on, then **All worst cases** on the Utopia. State the trade-off: −5,357 in the wildfire and landslide zones, +878 in river flood (still below the counting threshold), and quake shaking unchanged. End on the city with everything on. |

**Questions to prepare for** ("be ready to say why a project sits where it does"):
- *Why move people instead of building defenses?* The hazard layers are fixed worst cases. A seawall or firebreak doesn't change them, so these appear as unscored design measures.
- *Why did river flood get worse?* The replacement housing sits in a cell with a small river-flood share, and the ledger reports it.
- *Why not fix the earthquake?* 264,362 of 264,393 residents are in the shaking zone. Relocating within the city cannot change that, so the reply recommends seismic design instead.

## Before recording

- [ ] **Hosting.** Pages still needs Settings → Pages → GitHub Actions. demoreel needs a URL or a local `npm run dev`. Record with the internet on, because the map library loads from the web.
- [ ] **Shot 5 needs live mode.** Replay stores only the 4 accepted rounds, and the "Round rejected" banner appears only in a live job. Run `make backend` with `PANGEAI_MODE=live` and send request 5 from `demo/requests.yaml`. Alternatively, cut to the rejected-round text in `docs/qa/demo_run.md`, but that is weaker.
- [ ] **Shot 4 timing.** A live round takes about 30–60 s. Speed up the wait in the edit, or record the replay of round 1 instead.
- [ ] **Recording time.** The brief says 9 s of 3D footage took about 10 minutes to record. Start early.
- [ ] **Captions.** Rewrite demoreel's placeholder captions with the lines above. Check each one against the table below.
- [ ] **Hand-in.** Commit the zipped MP4 or add the YouTube link to the README.

## Caption sources

| Caption number | Value | Source |
|---|---|---|
| 264,393 residents | 264,392.57 | `twin/public/data/baseline/numbers.json` → `city.residents_2025` (check_city) |
| 193,467 in wildfire zone | 193,466.70 | `numbers.json` → `hazard.wildfire.residents_in_zone` |
| 140,655 in landslide zone | 140,655.29 | `numbers.json` → `hazard.landslide.residents_in_zone` (check_city) |
| Quake reaches nearly everyone | 264,361.63 | `numbers.json` → `hazard.quake_pga.residents_in_zone` (check_city) |
| −5,357 wildfire and landslide | −5,357.38 each | `twin/public/data/utopias/demo/ledger.json`, round 1 (receipts in `docs/qa/demo_run.md`) |
| +878 river flood | +877.59 | same ledger, round 1 |
| 28 ha of parks | 284,209 m² | ledger round 3 `delta.green_area` |
| Solar 4.70 vs 4.59 | 4.696 / 4.595 kWh/kWp/day | ledger round 4, `goal_met` lock text |
| 2 of 6 requests rejected | requests 1 and 5 | `docs/qa/demo_run.md` |
