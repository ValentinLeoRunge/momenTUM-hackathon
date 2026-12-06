# Ablauf: So bauen wir die Utopie-Stadt

Hackathon „Build Hard or Die Trying – Utopia vs the Earth“ (PangeAI, TUM.ai Summit)

---

Diese ursprünglichen Arbeitsnotizen beschreiben den geplanten Ablauf. Den aktuellen Stand, die vorhandenen Dateien und die offenen Aufgaben findet ihr im [Stadtplan](city-plan.md) und im [Projektüberblick](../README.md).

## Grundidee

Wir bauen keine echte Stadt. Wir bauen einen **datenbasierten Plan** und einen **digitalen Zwilling** (3D-Web-App).
Jede Entscheidung („was steht wo?“) wird mit einer Zahl aus dem PangeAI-Toolkit belegt, inklusive Quittung (`call_id`).

Bewertet wird der Vergleich **heute vs. unsere Utopie**:
Bei jeder Gefahr (Worst Case) müssen in unserem Plan **weniger Menschen und Gebäude** in der Gefahrenzone liegen als heute.
Gleichzeitig bleiben **alle heutigen Einwohner** in der Stadt (niemand wird weggeschickt).

---

## Die Regeln (Locks) – bei Verstoß 0 Punkte für das Projekt

- **Everyone stays:** Die heutige Bevölkerung (2025) wohnt komplett in unserer Stadt.
- **Worst case only:** Jede Gefahr im schlimmsten Fall der Daten:
  - Flusshochwasser 1-in-500 Jahre (`flood_river`)
  - Sturmflut 1-in-1000 Jahre (`storm_tide_rp1000`) + Meeresspiegel 2100 (`flood_coast`, `sea_level_2100`)
  - Hitze 2041–2060, Hoch-Emissions-Szenario (`hot_days`, `cooling_degree_days`)
  - Erdbeben (`quake_pga`), Erdrutsch (`landslide`), Bodenverflüssigung (`liquefaction`), Waldbrand (`wildfire`)
- **100.000 Einwohner** und **mindestens 2 echte Gefahren** in den Daten.
  Eine Gefahr zählt, wenn mindestens 10.000 Einwohner (oder 5 % der Stadt, falls weniger) in ihrer Zone leben.

---

## Schritt 1 – Stadt wählen und Baseline holen

1. `find_place` → Stadtgrenze als `ref` speichern.
   Beispiel: „Finde die Grenze von <Stadt> und speichere sie.“
2. `check_city` → prüft die Locks und liefert die **Baseline**:
   Einwohner 2025, pro Gefahr: Einwohner und Gebäude in der Zone, Grünflächen und Kohlenstoff heute.
3. Ergebnis + `call_id` sofort ins Log schreiben (`/log`).

Tipps:
- Grenze max. 10.000 km² / 64 Kacheln. Zu groß → nur den Stadtkern mit `save_shapes` speichern.
- Gute Wahl: eine Stadt mit 2–3 klaren Gefahren (z. B. Flussflut + Erdbeben). Gibt eine starke Vorher/Nachher-Geschichte.

---

## Schritt 2 – Die Erde der Stadt lesen (Gefahrenkarte)

1. `list_layers` → welche Layer sind live, und wann gilt ein Ort als „in der Zone“?
2. `export_grid` → GeoTIFFs über die Stadtgrenze (max. 10 Layer pro Export), z. B.:
   - Gefahren: `flood_river`, `flood_coast`, `quake_pga`, `liquefaction`, `landslide`, `wildfire`, `hot_days`
   - Grundlagen: `population`, `built_surface`, `elevation`, `slope`, `land_cover`
   - Energie: `solar_pvout`, `wind_power_100m`
   - Klima: `cooling_degree_days`
3. `export_features` → GeoJSON: `buildings`, `roads`, `railways`, `substations`, `power_lines`, `power_plants`, `waterways`, `protected_areas`.
   Max. 2.500 km² / 150.000 Features. Zu groß → die 4 Teilflächen einzeln exportieren.

**Wichtig:** Download-Links verfallen nach ca. 5 Minuten. Sofort herunterladen und in `/data` ablegen.

---

## Schritt 3 – Sichere Flächen finden

In `/analysis` (Python, z. B. rasterio/geopandas) aus den GeoTIFFs berechnen:

- **Sicher** = in **keinem** Worst Case in einer Gefahrenzone
- + flache Hangneigung (`slope`)
- + nicht in Schutzgebieten (`protected_areas`)
- + nicht auf dauerhaftem Wasser (`water_occurrence`)

Ergebnis: eine Karte der Flächen, auf denen gebaut werden darf.

---

## Schritt 4 – Umsiedeln innerhalb der Stadt

1. Aus `population` × Gefahrenzonen: Wie viele Menschen wohnen heute in welcher Zone?
2. Diese Menschen bekommen neue Wohnviertel auf den sicheren Flächen (Schritt 3).
3. Die frei werdenden Flächen in Gefahrenzonen werden **Parks, Retentionsflächen, Wald, Feuchtgebiete**
   → zählt zusätzlich für „Sustainable“ (Grün, Biomasse).
4. Kontrolle: Summe aller `residents` in unserem Plan = Einwohner 2025 laut `check_city`.

---

## Schritt 5 – Systeme platzieren (jedes mit Zahl + call_id)

| System | Wo hin? | Welche Daten belegen es? |
|---|---|---|
| Solarparks | wo der Solarertrag am höchsten ist, außerhalb der Gefahrenzonen | `solar_pvout`, `solar_ghi` |
| Windkraft | wo die Windleistung am höchsten ist | `wind_speed_100m`, `wind_power_100m` |
| Stromnetz | ausgelegt auf die heißeste prognostizierte Kühllast, nahe bestehender Umspannwerke | `cooling_degree_days`, `substations`, `power_lines` |
| ÖPNV / Straßen | wo die Menschen tatsächlich wohnen | `population`, `roads`, `railways` |
| Bäume, Schatten, Wasser | wo die Hitze am stärksten ist und es wenig Grün gibt | `hot_days`, `greenness`, `tree_height`, `land_cover` |
| Schutzräume + Fluchtwege | auf sicherem Grund, nah an dicht besiedelten Gebieten | alle Gefahren-Layer, `population`, `slope` |

Zusätzliche „Utopie-Features“ über das Minimum hinaus bringen Punkte bei Flair (40 Punkte).
Sie müssen dieselben Prüfungen bestehen.

---

## Schritt 6 – Plan speichern und prüfen

1. Alle Wohnviertel und Projekte mit `save_shapes` speichern.
   - Pro Feature `residents` und `built_m2` setzen (Zahlen ≥ 0, jede `id` nur einmal).
   - Max. 50 Features / 2.000 Eckpunkte pro Aufruf, weitere mit `append_to` anhängen (gibt neuen `ref`).
2. `read_sites` → pro Standort: Gefahrenwerte, Einwohner/Gebäude in jeder Zone, Distanzen zu Infrastruktur.
   Max. 50 Standorte / 10 Layer pro Aufruf, weiter mit `next_offset`.
3. Vergleich mit der Baseline aus Schritt 1, **Gefahr für Gefahr**:
   - Betroffene Einwohner: heute X → Utopie Y (Y muss kleiner sein)
   - Betroffene Gebäude: heute X → Utopie Y
4. Liegt ein Standort noch in einer Zone → verschieben, neu speichern, neu prüfen.

---

## Schritt 7 – Den digitalen Zwilling bauen (`/twin`)

Vorschlag Technik: **MapLibre GL + deck.gl** (einfach) oder **CesiumJS** (echtes 3D-Gelände).

Funktionen, die der Zwilling haben muss:
- **3D-Gebäude:** heutige Gebäude aus `export_features` (grau), unsere neuen Viertel und Projekte (farbig), nach Höhe extrudiert.
- **Klickbar:** Jedes Projekt öffnet ein Panel mit seinen Zahlen und der `call_id`.
- **Worst-Case-Schalter:** pro Gefahr ein Toggle. Eingeschaltet → Zone wird eingeblendet, betroffene Gebäude rot, sichere bleiben stehen.
- **Zähler:** „betroffen: heute X vs. Utopie Y“ pro Gefahr.
- **Kameraflug:** vordefinierte Route für die 3-Minuten-Vorführung, endet mit **allen Worst Cases eingeschaltet**.

GeoTIFFs vorher mit GDAL/Python in PNG-Overlays oder Polygone umwandeln, damit der Browser sie anzeigen kann.

---

## Schritt 8 – Film mit demoreel

1. Einmalig installieren:
   `claude plugin install demoreel --marketplace PangeAI-Inc/demoreel`
2. Im Projektordner zu Claude: „make a video of our hackathon project“
3. Storyboard abstimmen → Ergebnis: 60-Sekunden-MP4, 1920×1080, mit Untertiteln.

Benötigt: ffmpeg, Node.js mit npx, Python 3, ein eigener Musiktrack (≥ 60 s).
- **Früh anfangen:** 9 Sekunden Aufnahme dauerten im Test ca. 10 Minuten.
- **Mit Internet aufnehmen:** sonst lädt die Kartenbibliothek nicht.
- **Alle Untertitel umschreiben:** nur Zahlen behaupten, die eine Quittung haben.

---

## Schritt 9 – Abgabe (ein GitHub-Repo)

```
/data        Stadtgrenze, GeoTIFFs, GeoJSONs, unsere Projekt-Shapes
/log         Tool-Call-Log mit allen call_ids (Quelle + Schritt pro Zahl)
/analysis    Skripte: sichere Flächen, Umsiedlung, Vorher/Nachher-Bilanz
/twin        die 3D-Web-App
README.md    verweist auf alle Teile + Film (gezipptes MP4 oder YouTube-Link)
```

Checkliste:
- [ ] Code
- [ ] Daten, Stadtgrenze und Tool-Call-Log
- [ ] Digitaler Zwilling (öffnet sich und spielt die Worst Cases ab)
- [ ] Film (MP4 gezippt oder YouTube-Link im README)
- [ ] README, das auf alles verweist

---

## Goldene Regeln

- **Jede Zahl braucht eine `call_id`.** Die Jury rechnet 5 zufällige Zahlen nach. Eine erfundene Zahl → Kategorie = 0.
- **Eigene Daten** zählen nur, wenn das Log Quelle und Rechenschritt zeigt.
- **Das Toolkit ist der Maßstab.** Weichen eigene Daten ab → beide zeigen und begründen.
- **„Call again“** = Tool rechnet noch. Mit denselben Argumenten erneut aufrufen.
- **Grenzen der Daten offen sagen** (z. B. Hitze nur ca. 28 km Auflösung, kein Live-Verkehr) – zählt als Nachweis.

---

## Bewertung (Überblick)

| Kategorie | Punkte | Worum es geht |
|---|---|---|
| Hazard-proof | 30 | weniger Menschen/Gebäude in jeder Worst-Case-Zone als heute |
| Smart | 15 | jedes System (Strom, Verkehr, Schatten, Schutzräume) mit belegten Zahlen |
| Sustainable | 15 | Solar/Wind nach Atlas, mehr Grün und Kohlenstoff als heute |
| Flair | 40 | Kreativität, Optik, Flythrough, Extra-Features |
| Bonus | +10 | eigenes Modell, das auf Satellitenbildern erkennt, was in Gefahrenzonen steht (`find_scenes`) |
