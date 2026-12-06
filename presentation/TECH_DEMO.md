# MetroMind technical walkthrough

MetroMind turns plain-language requests into city redesign proposals and checks them against real hazard data from PangeAI before accepting them. An interactive 3D twin compares the original city and the redesign under the same worst-case hazards, showing how many fewer people are exposed and where each number comes from.

[Open the walkthrough](tech-demo.html). The page embeds the built MetroMind app and drives its real map, city chat, hazard cards and evidence controls. The timeline and short source excerpts are embedded in the HTML. The twin uses the saved Current Best design in replay mode.

Build the twin and serve the repository root:

```sh
npm --prefix twin ci
npm --prefix twin run build
python3 -m http.server 8765 --bind 127.0.0.1
```

Open [the local walkthrough](http://127.0.0.1:8765/presentation/tech-demo.html). Use the chapter picker or scrubber to rehearse. During playback, a tracked cursor moves to each control, labels the action, and pulses when the click fires in the twin. For a clean take, enter **Fullscreen**, start your recorder, press **H** to hide playback controls, and press **Space** to play. The final view holds at 0:40. A recorder can open [automatic playback without controls](http://127.0.0.1:8765/presentation/tech-demo.html?autoplay&record), which waits for the twin to load before starting. Use `?t=20` to jump to a timestamp.

| Time | Actual software view | Code excerpt |
|---|---|---|
| 0:00–0:04 | Accepted city overview | State, ledger and geometry loading |
| 0:04–0:09 | Saved Round 1 in city chat | PangeAI save readback and verification |
| 0:09–0:20 | Original wildfire view, then Utopia under the same layer | Exposure difference calculation |
| 0:20–0:27 | Wildfire details and Utopia resident-count evidence | Signed ledger terms and source IDs |
| 0:27–0:36 | Central Terraces commons and its boundary evidence | Whole-polygon containment check |
| 0:36–0:40 | Return to Overview and activate all six hazard controls | Activating hazard groups |

The server has no live API proxy. City chat demonstrates a real accepted round from the saved history. Record at 1920 × 1080 for legibility, then add narration and any required title or partner cards in the video editor.
