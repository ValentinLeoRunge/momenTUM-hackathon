# MomenTUM Hackathon × PangeAI Challenge: Full Context

Sources:
- Event page (Luma): https://luma.com/0qlwf7ti?tk=UOoh1p
- Challenge brief (PangeAI): https://show.pangeai.com/hackathon-brief/_v6-d8eb67d3/#guide (data version 2026-11-30c)

---

## 1. The event: MomenTUM Hackathon (TUM.ai Summit)

| | |
|---|---|
| **Organiser** | TUM.ai (first MomenTUM Summit) |
| **Location** | Antler HQ, 144 Townsend St, San Francisco, CA 94107 |
| **Who** | Students from TUM, Stanford and Berkeley; ~130 builders; host approval needed |
| **Teams** | Up to 3 people (solo welcome, team up on site) |
| **Cost** | Free, food included |
| **Prizes** | $9K+ cash, plus hardware and credits (no split published) |
| **Challenges** | From Cognition, Modal, PangeAI and others; tech mentors on site |
| **Partners** | Anthropic, OpenAI, Cognition, Rosberg Ventures, Modal, Headline, Antler, Chalk, Hone, PangeAI, Dryft, Attention Engineering, Proregal |

### Schedule (San Francisco time, PST)
- **Fri Dec 4**: Welcome party at Headline HQ (Presidio)
- **Sat Dec 5**: 09:00 registration · 10:00 kickoff and speakers · challenge presentations · **11:30 hacking starts** · dinner and side quest · hacking overnight
- **Sun Dec 6**: **13:00 hacking ends** (= 22:00 Berlin) · pitches · 16:00 prize ceremony and afterparty · 18:00 end
- **Mon–Tue Dec 7–8**: Office visits, workshops, VC dinner (selected participants only)

### Pitch / jury
Teams pitch to founders and investors (incl. Headline and Antler). Jury and speakers include Moritz Stephan (Hone), Tim Saval, Leonhard Spiegelberg (Chalk), **Johanna von der Leyen (PangeAI)**, Luis Schmitz (Headline), Faidra Patsatzi and François Levy (Asage), Mike Mahlkow, Sami Haddouti, Julian Windeck (Attention Engineering), Alina Knobloch (Antler).

> The Luma page has no judging criteria; those live in the PangeAI brief below.

---

## 2. The PangeAI challenge: "Build Hard or Die Trying: Utopia vs the Earth"

**Pitch:** You have total control over a city (unlimited money, no committees). Pick a city anywhere on Earth and turn it into the place everyone wants to live. *"Think SimCity, except the planet has a veto."* Every project must survive the real Earth, and you have to prove it with data.

### The five steps
1. **Pick a city**: anywhere, ≥100,000 people, ≥2 real hazards in PangeAI's data.
2. **Read its Earth**: floods, quakes, landslides, fire, heat, sun, wind (from the toolkit).
3. **Design the utopia**: every project goes where the numbers allow.
4. **Build its digital twin**: a 3D city you can fly through and click.
5. **The Earth's turn**: switch on each worst case and show what still stands.

### The minimum utopia (what "safe" means is set by the data, not by you)
1. **Hazard-proof**: prepared for every possible situation.
2. **Smart**: the city runs on what its place gives it:
   - Sun, wind and grid sized for the **hottest projected cooling demand**
   - Transit and roads where people actually live
   - Shade, trees and water where the heat lands
   - Shelters and evacuation routes on safe ground, close to the people who need them
3. **Sustainable**: clean power where sun/wind are strongest, land kept green.
4. **Everyone stays**: population is fixed; house everyone who lives there today.

### The locks: break one and that project scores **0**
- **Everyone stays**: nobody is moved out; today's population all housed.
- **Worst case only**: each hazard at the worst the data holds:
  - 1-in-500-year river flood
  - 1-in-1000-year storm tide
  - 2100 sea level
  - 2041–2060 heat, high-emissions scenario
  - quake, landslide and liquefaction maps
- **100,000 people**: at least that many, with at least two real hazards.

---

## 3. ⭐ Grading: how you are judged

**100 points + 10 bonus**

| Category | Points | What gets checked |
|---|---|---|
| **Hazard-proof** | **30** | Fewer people **and** buildings in harm's way than today's city, **in each worst case, hazard by hazard**. Judges **re-run it with their own tools**. |
| **Smart** | **15** | Each system (power, transport, shade, shelters) **cites the numbers that place it**. Judges **re-check five**. |
| **Sustainable** | **15** | Clean power sited on the **solar and wind atlases**; land kept green or carbon-rich **vs. today** (land cover, biomass, soil carbon). |
| **Flair** | **40** | Creativity, looks, **the flythrough**, and utopia features **beyond the minimum**, each passing the same checks. |
| **Bonus: own model** | **+10** | See below. |

### Hard rules that can zero you
- **Judges only see your GitHub repo** and what it links to. Not there = not judged.
- **Judges re-run 5 random numbers from your tool-call log. One made-up number zeroes that whole category.**
- **A project that breaks a lock scores nothing.**
- **Your twin must open and play the worst cases** or it isn't judged.
- **Live demo: you fly the judges through your twin for 3 minutes, ending with the worst cases switched on.**
- Numbers from your own data count **only if your log shows the source and the step**.
- Using Claude is fine and encouraged, but **be ready to explain why each project sits where it does**.
- Everything is judged **inside your city boundary**.

### Bonus (+10): your own model
Train a model that spots, **from satellite images alone**, what already stands in a hazard zone: buildings, building sites, parks, liveable areas. The zone can be today's, a possible one, or a worst case. Use your own imagery or a free 10 m Sentinel-2 scene via `find_scenes`. Judges **check 10 of its finds by eye** against the imagery and hazard layers.

### Where the points really are
- **Flair (40)** is the largest category: the 3D twin's look, the flythrough and extra features matter most.
- **Hazard-proof (30)** is independently re-computed, so compare *today vs. your plan* per hazard, using the same tools (`check_city` / `read_sites`) the judges use.
- **Smart + Sustainable (30)** are about **receipts**: every placement backed by a cited, re-runnable number.
- Fabrication risk is **asymmetric**: one bad number wipes a whole category.

---

## 4. What you hand in: one GitHub repo

| # | Item | Notes |
|---|---|---|
| 01 | **Code** | Everything in one repo, with a **README pointing to each part**. Organisers will say how to send the link. |
| 02 | **Data** | Data files made/used, **city boundary**, **tool-call log**, and the numbers behind each project, each with its **receipt (call_id)**. |
| 03 | **Digital twin** | 3D, fly-through, clickable. Every project opens to its numbers; every worst case can be switched on. |
| 04 | **Film** | One-minute film made with **demoreel**. Commit as **zipped MP4** or put a **YouTube link in the README**. |

**Pre-submission checklist**
- [ ] Code
- [ ] Data, city boundary, tool-call log
- [ ] Digital twin
- [ ] Film (zipped MP4 or YouTube link in README)
- [ ] README pointing to all of the above

---

## 5. Setup

1. **Sign up with the hackathon link** (Google, Microsoft or email). The normal PangeAI sign-up won't let you in.
2. **Connect your agent**: add a custom connector in Claude with `https://mcp.pangeai.com/mcp`, sign in, click Accept. Test by asking which data layers are available.

---

## 6. The toolkit (PangeAI MCP)

8 tools, 40 data layers (35 live, 5 coming).

**How calls work**
- Each call gets up to **45 s**. Big jobs return *"call again with the same arguments"*; repeat exactly and it continues. No receipt until finished.
- Every finished answer has a **receipt (`call_id`)**. Keep it with the number it backs.
- Download links (GeoTIFF, GeoJSON) **expire ~5 minutes** after the reply. Save immediately.
- `find_place` and `save_shapes` return a **ref** (saved boundary/shape key) that other tools take as input.
- Export areas: a box, a point + radius (≤50 km), or a ref.

### The 8 tools

| # | Tool | Does | Key limits |
|---|---|---|---|
| 1 | `find_place` | Place name → saved city boundary (ref, area km², outline) | One match per call; refine with country / admin level (2 country, 4 region, 5–10 districts/cities). Warns >10,000 km² |
| 2 | `save_shapes` | Save your own points/lines/polygons (city core, project sites) | 1–50 features, 2,000 vertices per call; `append_to` adds more (new ref). `residents`, `built_m2` ≥ 0; unique ids |
| 3 | `check_city` | Scores boundary against the locks: 2025 residents; per-hazard residents and buildings in zone; pass/fail; green cover and carbon; coastal flood inputs | ≤10,000 km², ≤64 grid tiles. Nested zones count once (quake shaking + liquefaction = one) |
| 4 | `read_sites` | Per-site layer values, hazard exposure, distance to railways/substations/power lines/plants/waterways/protected areas | ≤50 sites, ≤10 layers per call (page with `next_offset`); polygons ≤10,000 km², ≤64 tiles total |
| 5 | `export_grid` | GeoTIFF of up to 10 layers (one band per layer/class + in-zone band for hazards) | Cell 10–1000 m (snapped to 10/20/50/100/200/500/1000); ≤1M cells (16M across bands); grid layers only |
| 6 | `export_features` | GeoJSON of buildings, roads, railways, substations, power lines, power plants, waterways, protected areas | ≤2,500 km², ≤150,000 features; too big → split into 4 areas; big exports keep building, call again in ~10 s |
| 7 | `find_scenes` | Clearest Sentinel-2 scene at a point (10 m RGB link, date, footprint) | Date range ≤10 years; <60% cloud; full scene (clip yourself); plain URL, doesn't expire in 5 min |
| 8 | `list_layers` | All layers with unit, resolution, years, hazard zone rule, live/coming | Filter by theme: hazard, people, land, energy, climate, infrastructure, imagery |

### Data layers (resolution at the equator)

**Hazard (11, all live)**

| Layer | Measures | Unit, res. | Source |
|---|---|---|---|
| `flood_river` | 1-in-500-yr river flood depth | m, 90 m | JRC v2.1 |
| `flood_river_rp100` | 1-in-100-yr river flood depth | m, 90 m | JRC v2.1 |
| `flood_river_rp10` | 1-in-10-yr river flood depth | m, 90 m | JRC v2.1 |
| `flood_coast` | Storm tide + sea-level rise 2100 depth | m, 30 m | Copernicus GLO-30, COAST-RP, IPCC AR6 |
| `sea_level_2100` | Sea-level rise by 2100 | m | IPCC AR6 |
| `storm_tide_rp1000` | 1-in-1000-yr storm tide | m | COAST-RP |
| `quake_pga` | Peak ground accel., 475-yr RP | g, 5 km | GEM 2023 |
| `liquefaction` | Liquefaction likelihood | class, 1 km | Zorn & Koks |
| `landslide` | Landslide likelihood | class, 1 km | NASA |
| `wildfire` | Wildland-urban interface 2020 + burns 2017–2024 | class, 10 m | Global WUI, MODIS |
| `hot_days` | Days/yr >35 °C, 2041–2060 | days/yr, ~28 km | NEX-GDDP-CMIP6 |

**People**: `population` (2025, people/ha, 100 m, GHSL) · `built_surface` (2025, m²/ha, 100 m) · *coming:* `night_lights`, `travel_time`

**Land**: `land_cover` (2021, 10 m, ESA WorldCover) · `tree_height` (2020, 10 m, ETH) · `greenness` (NDVI 2024, 250 m) · `water_occurrence` (1984–2021, 30 m) · `elevation` (30 m) · `slope` (30 m) · `biomass` (2010, Mg C/ha, 300 m) · *coming:* `soil_carbon`

**Energy**: `solar_pvout` (kWh/kWp/day, 1 km) · `solar_ghi` (kWh/m²/day, 250 m) · `wind_speed_100m` (m/s, 1 km) · `wind_power_100m` (W/m², 1 km)

**Climate**: `cooling_degree_days` (2041–2060, base 18 °C, ~28 km) · *coming:* `street_heat`, `air_quality`

**Infrastructure (all features unless noted)**: `buildings` (with height) · `building_height_100m` (2018, m, 100 m) · `roads` · `railways` · `substations` · `power_lines` (kV) · `power_plants` (MW, WRI) · `waterways` · `protected_areas`

**Imagery**: `scene`, Sentinel-2 true colour from 2017, 10 m, via `find_scenes`

**Data caveats to state in your plan (counts toward proof):** heat and cooling are ~28 km (city-wide climate, not per street); liquefaction and landslide are 1 km classes; no live traffic or sensor data.

### Rules of thumb
- Keep **every** `call_id`. Five random ones get re-run.
- Residents in a zone = 2025 population at 100 m, counting only the part of each cell inside **both** your shape and the hazard zone.
- A hazard **counts toward the lock** when ≥10,000 residents, or 5% of the city if that is fewer, live in its zone.
- **The toolkit is the yardstick.** If your data disagrees, show both and explain why.

### When a tool says no

| Error | Why | Fix |
|---|---|---|
| Area too large | >10,000 km² / 64 tiles (`check_city`, `read_sites`); >64 tiles (`export_grid`); >2,500 km² (`export_features`) | Save just the urban core with `save_shapes`; export each of the 4 split areas |
| Place not found | No match / no boundary at that level / wrong country | Other spelling, country or admin level |
| Too many features | >150,000 | Export each smaller area returned |
| Too many cells | >1M cells or >16M across bands | Use the cell size and band count it suggests |
| Unknown layer | Typo or a "coming" layer | Use suggested name; check `list_layers` |
| Busy / timeout | No free slot or read timed out | Wait the stated seconds, call again |

---

## 7. Making the film (demoreel)

Claude Code plugin from PangeAI. Produces a 60 s, 1920×1080 MP4 with captions and your music (PangeAI intro → your project → team → PangeAI outro).

```bash
claude plugin install demoreel --marketplace PangeAI-Inc/demoreel
```
Then in the project folder: *"make a video of our hackathon project"*. It drafts a storyboard first, then records and cuts.

- **Needs:** project name, team, one-sentence description, where it runs (URL or repo), **a music track ≥60 s (bring your own)**.
- **Requires:** ffmpeg, Node.js with npx, Python 3. Tested on macOS.
- **Start early:** 3D twins record slowly (9 s of footage took ~10 min in their test, with no progress shown).
- **Rewrite every caption**; only claim numbers backed by a receipt.
- **Record with internet on** (map libraries load from the web).
- Hand in as zipped MP4 in the repo or YouTube link in the README.