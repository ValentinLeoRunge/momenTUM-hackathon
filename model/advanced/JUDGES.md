# Satellite bonus: judge finds

Sample only the [submitted GeoJSON](results/finds.geojson). The [offline atlas](results/judge.html) shows the same finds. Download the HTML and open it in a browser for the interactive layers.

Each chip shows April 2019, May 2026, then May 2026 with the primary hazard in orange and the model support outlined. Building and change clusters may be disconnected where intervening cells fail the quality gates. The four held-out folds are mosaicked before polygonizing, but unscored validation margins can still cut off real development. Populated outlines follow low-vegetation image support and do not touch the validation tile margins; they are not administrative neighbourhood boundaries.

Every outlined pixel is held out from its scoring model and scores at least 0.9. Each find contains at least 30 eligible pixels. Scores are against weak labels or are uncalibrated change evidence; they do not certify park use, active construction or habitability.

## Headline finding

**New and unmapped, April 2019–May 2026.** Any cell touched by a checked-in Overture footprint was excluded, including already-mapped new buildings. These numbers are for the screened portion of each zone, not the whole zone.

The team's AI agent visually checked 15 of 15 eligible clusters against both Sentinel-2 dates. **8 of 15 (53.3%; Wilson 95% interval 30.1%–75.2%)** showed visible new buildings or settlement. Unclear cases count as not confirmed. This is a visual audit, not field truth.

| Hazard | Held-out area screened | Raw candidate area | Audit-adjusted area (95% range) | Audit-adjusted home equivalents (95% range) |
| --- | ---: | ---: | ---: | ---: |
| Wildfire | 52.6% (945,760/1,797,028 cells) | 19.33 ha | 10.31 ha (5.82–14.53) | 441 (249–622) |
| Landslide | 49.8% (672,958/1,350,700 cells) | 6.27 ha | 3.34 ha (1.89–4.71) | 132 (75–186) |

**5.51 raw candidate ha** fall in both screened zones; do not add the totals. The adjustment applies one cluster-level share to both zones. Clusters vary in size, so this is a scenario, not measured pixel-level precision. The Wilson range is a binomial reference, not sampling uncertainty about this fully reviewed pool. It does not capture reviewer error, mapping gaps or home-size assumptions.
The home-equivalent estimate assumes the same building coverage as existing settled cells in each zone and one median mapped footprint per home. It is not a count of new homes. The polygons may represent roads, other surfaces, or false positives; missing Overture footprints do not show that a site was unpermitted or that it is missing from an official inventory. The screen does not extrapolate to clouds or validation margins.

![Map of candidate cells in wildfire and landslide zones](results/headline.png)

[Audit labels and chip paths](results/audit.csv) · [Audit montage](results/audit_montage.png) · [Numbers, assumptions, and source receipts](results/headline.json). This analysis is separate from the judge sampling pool.

## region-01 · Populated built-up area

- **Location:** -33.05976, -71.59865
- **Primary hazard:** landslide — landslide is moderate or above (codes 3, 4, 5)
- **Held-out score:** 1.000 · **Support:** 93 pixels

![Populated built-up area: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-01.png)

## region-02 · Populated built-up area

- **Location:** -33.09951, -71.66361
- **Primary hazard:** landslide — landslide is moderate or above (codes 3, 4, 5)
- **Held-out score:** 0.999 · **Support:** 57 pixels

![Populated built-up area: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-02.png)

## region-03 · Vegetated open space in built-up areas

- **Location:** -33.11515, -71.66580
- **Primary hazard:** landslide — landslide is moderate or above (codes 3, 4, 5)
- **Held-out score:** 0.999 · **Support:** 116 pixels

![Vegetated open space in built-up areas: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-03.png)

## region-04 · Vegetated open space in built-up areas

- **Location:** -33.06465, -71.58053
- **Primary hazard:** landslide — landslide is moderate or above (codes 3, 4, 5)
- **Held-out score:** 0.998 · **Support:** 45 pixels

![Vegetated open space in built-up areas: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-04.png)

## region-05 · New built surface candidate

- **Location:** -33.06605, -71.60831
- **Primary hazard:** landslide — landslide is moderate or above (codes 3, 4, 5)
- **Held-out score:** 0.996 · **Support:** 103 pixels

![New built surface candidate: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-05.png)

## region-06 · Populated built-up area

- **Location:** -33.05076, -71.59362
- **Primary hazard:** landslide — landslide is moderate or above (codes 3, 4, 5)
- **Held-out score:** 0.993 · **Support:** 43 pixels

![Populated built-up area: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-06.png)

## region-07 · New built surface candidate

- **Location:** -33.06481, -71.56817
- **Primary hazard:** landslide — landslide is moderate or above (codes 3, 4, 5)
- **Held-out score:** 0.988 · **Support:** 185 pixels

![New built surface candidate: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-07.png)

## region-08 · Building cluster

- **Location:** -33.05460, -71.61263
- **Primary hazard:** landslide — landslide is moderate or above (codes 3, 4, 5)
- **Held-out score:** 0.933 · **Support:** 33 pixels

![Building cluster: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-08.png)

## region-09 · Building cluster

- **Location:** -33.05824, -71.60888
- **Primary hazard:** landslide — landslide is moderate or above (codes 3, 4, 5)
- **Held-out score:** 0.928 · **Support:** 38 pixels

![Building cluster: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-09.png)

## region-10 · Building cluster

- **Location:** -33.03742, -71.58707
- **Primary hazard:** landslide — landslide is moderate or above (codes 3, 4, 5)
- **Held-out score:** 0.925 · **Support:** 30 pixels

![Building cluster: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-10.png)

## region-11 · Building cluster

- **Location:** -33.05709, -71.59712
- **Primary hazard:** landslide — landslide is moderate or above (codes 3, 4, 5)
- **Held-out score:** 0.914 · **Support:** 36 pixels

![Building cluster: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-11.png)

## region-12 · Populated built-up area

- **Location:** -33.10934, -71.66750
- **Primary hazard:** wildfire — WUI 2020, and any burn 2017-2024
- **Held-out score:** 1.000 · **Support:** 32 pixels

![Populated built-up area: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-12.png)

## region-13 · Vegetated open space in built-up areas

- **Location:** -33.05756, -71.57016
- **Primary hazard:** wildfire — WUI 2020, and any burn 2017-2024
- **Held-out score:** 1.000 · **Support:** 69 pixels

![Vegetated open space in built-up areas: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-13.png)

## region-14 · New built surface candidate

- **Location:** -33.11752, -71.58551
- **Primary hazard:** wildfire — WUI 2020, and any burn 2017-2024
- **Held-out score:** 0.990 · **Support:** 510 pixels

![New built surface candidate: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-14.png)

## region-15 · Building cluster

- **Location:** -33.11838, -71.58286
- **Primary hazard:** wildfire — WUI 2020, and any burn 2017-2024
- **Held-out score:** 0.912 · **Support:** 34 pixels

![Building cluster: 2019, 2026, and 2026 with the fitted polygon and hazard](results/chips/region-15.png)
