# Current judging evidence

The reference for this analysis is intervention head `e8b9ec8bfea88217` with baseline boundary `3f0ba727d07dd132`. Figures cover cumulative exposure from the original baseline through the current design.

| Worst case | Residents today → plan | Building footprint today → plan (m²) |
|---|---:|---:|
| Wildfire | 193,467 → 149,696 | 9,981,157 → 8,498,503 |
| Landslide | 140,655 → 97,137 | 5,647,029 → 4,179,039 |
| River flood | 102 → 26 | 10,049 → 3,109 |
| Coastal flood | 294 → 246 | 30,877 → 25,861 |
| Earthquake shaking | 264,362 → 264,362 | 12,468,514 → 12,006,945 |
| Liquefaction | 0 → 0 | 0 → 0 |
| Extreme heat | 0 → 0 | 0 → 0 |

Building footprint uses the same m² measure as PangeAI's `built_m2_in_zone`. For each hazard, start with the official city count, subtract the toolkit reading for each clearance and add the saved housing allocation multiplied by the toolkit's zone share for its site. The same method uses assigned residents for population and the saved `built_m2` design input for footprint. The footprint calculation allocates the saved footprint uniformly across each housing site's hazard share. It estimates exposure from the planning polygons, rather than counting individual rendered structures. Zero values are results at the toolkit's current thresholds. The citywide shaking population stays fixed in the model. Within this accounting, none of the reported exposure metrics increases.

[Exact values, receipt paths and signed ledger terms](current-best-hazard-evidence.json). Run `.venv/bin/python scripts/build_judging_evidence.py` to regenerate the evidence and verify all inputs against their saved sources. The intervention head contains the relocation design. A whole-city export with unchanged households and an independent whole-city evaluation remain outstanding.

## Live PangeAI verification

The live rerun reproduced five values from four distinct receipts at data version `2026-12-02b`, including the baseline wildfire building footprint. A full paginated readback of `e8b9ec8bfea88217` matched all 222 intervention IDs and echoed resident allocations. Every returned intervention passed the official boundary check. [Rerun arguments, source paths, results and receipt IDs](current-best-judging-rerun.json).

## Sustainability tradeoffs

| Evidence | Result |
|---|---:|
| Official baseline green land | 27,000 ha |
| Official baseline biomass carbon | 860,189 t C |
| Housing site polygons, combined | 213.8 ha |
| Area-weighted NDVI across the 31 housing sites | 0.631 |
| Housing sites with reported zero existing built surface | 31 of 31 |
| Scored green-area additions | 0 m² |
| Scored energy sites | 0 |

The green-land and biomass-carbon baselines come from `check_city` receipt `636d7db8eb25ea4e`. Soil carbon was unavailable in that response. Housing totals use toolkit area and greenness readings. The area covers the complete site polygons and does not quantify actual land clearing. The fixed wildfire layer does not model a new interface created by development on vegetated land. Clearing and vegetation management can reduce green cover or carbon, and the current design has no measured net balance. The ravine landscape and backup solar installations are design measures. Their benefits require land-cover and carbon accounting or site-specific energy analysis before they can contribute to a measured sustainability claim. [Measurement sources and per-site readings](current-best-hazard-evidence.json).

Future discussion should prioritize preserving trees and checking whether existing disturbed land can accommodate more of the housing program, then assess the green-land and carbon balances before proposing additional projects.
