# MetroMind technical walkthrough

MetroMind turns plain-language requests into city redesign proposals and checks them against real hazard data from PangeAI before accepting them. An interactive 3D twin compares the original city and the redesign under the same worst-case hazards, showing how many fewer people are exposed and where each number comes from.

[Open the walkthrough](tech-demo.html). The page embeds the built MetroMind app and drives its real map, city chat, hazard cards and evidence controls. The timeline is embedded in the HTML. The twin uses the saved Current Best design in replay mode.

Build the twin and serve the repository root:

```sh
npm --prefix twin ci
npm --prefix twin run build
python3 -m http.server 8765 --bind 127.0.0.1
```

Open [the local walkthrough](http://127.0.0.1:8765/presentation/tech-demo.html). Use the chapter picker or scrubber to rehearse. During playback, a tracked cursor moves to each control, labels the action, and pulses when the click fires in the twin. For a clean take, enter **Fullscreen**, start your recorder, press **H** to hide playback controls, and press **Space** to play. The film ends on the outro at 1:00. We did not use the demoreel tool, so the page plays PangeAI's intro and outro clips from `assets/` and draws the title and team cards itself. A recorder can open [automatic playback without controls](http://127.0.0.1:8765/presentation/tech-demo.html?autoplay&record), which waits for the twin to load before starting. Use `?t=20` to jump to a timestamp.

| Time | View |
|---|---|
| 0:00–0:03 | PangeAI intro clip (`assets/pangeai-intro.mp4`, 1920×1080, from the demoreel plugin) |
| 0:03–0:06 | MetroMind title card |
| 0:06–0:10.5 | Original city with the wildfire layer: 193,467 residents exposed |
| 0:10.5–0:21 | City chat: choose Safety and Wildfires, type the first saved request, press Send |
| 0:21–0:29 | The accepted reply: 25,396 rehoused, 25,129 fewer in the wildfire zone, 24,877 fewer in the landslide zone |
| 0:29–0:39.5 | Largest cleared hotspot, Original ↔ Utopia after the first prompt under the same wildfire layer |
| 0:39.5–0:46 | Full example utopia without the new homes: 43,771 fewer in the wildfire zone |
| 0:46–0:49.3 | Improving quality of living: the Saturday market plaza |
| 0:49.3–0:52.5 | Improving sustainability: a greenway on cleared hotspot land (design measure, unscored) |
| 0:52.5–0:55 | Team card: Arthur Zangerl, Max Gossner, Valentin Runge |
| 0:55–1:00 | "Created with PangeAI" outro clip (`assets/pangeai-outro.mp4`, 1920×1080, from the demoreel plugin) |

The server has no live API proxy. The typed prompt and Send click are a replay: the reply, map and counts are the saved first round of the example utopia (PangeAI state `d4905886c26d6189`), shown with the twin's new prompt selector. Record at 1920 × 1080 for legibility, then add narration and any required title or partner cards in the video editor.
