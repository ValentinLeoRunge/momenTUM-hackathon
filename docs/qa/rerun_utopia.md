# Utopia receipt re-runs · demo

Sample seed 20261205. 10 recorded values from 10 distinct original receipts.

| Source | Key and source path | Expected | Reproduced | Original receipt | Re-run receipt | Original data version | Re-run data version | Match |
|---|---|---:|---:|---|---|---|---|---|
| Ledger | `hazard.flood_coast.residents_in_zone` · `payload.sites.0.exposure.flood_coast.residents_in_zone` | 0 | 0 | 31fcb3dadc191732 | 31fcb3dadc191732 | 2026-12-02b | 2026-12-02b | ✓ |
| Ledger | `energy.r4-solar_array.solar_pvout` · `payload.sites.0.values.solar_pvout.mean` | 4.696257858484372 | 4.696257858484372 | aee30eaa4d1a6c95 | aee30eaa4d1a6c95 | 2026-12-02b | 2026-12-02b | ✓ |
| Ledger | `hazard.wildfire.residents_in_zone` · `payload.hazards.5.residents_in_zone` | 193466.7019095356 | 193466.7019095356 | 636d7db8eb25ea4e | 636d7db8eb25ea4e | 2026-12-02b | 2026-12-02b | ✓ |
| Ledger | `green_area` · `payload.sites.0.area_m2` | 284209.005977571 | 284209.005977571 | 80f4cfc7ab6e7cf7 | 80f4cfc7ab6e7cf7 | 2026-12-02b | 2026-12-02b | ✓ |
| Ledger | `energy.r4-solar_array.area` · `payload.sites.0.area_m2` | 66693.04081073694 | 66693.04081073694 | 12e0a119e33a9874 | 12e0a119e33a9874 | 2026-12-02b | 2026-12-02b | ✓ |
| Numbers | `site.r1-feedback.priority.b_38_10` · `payload.sites.1.exposure.wildfire.residents_in_zone` | 3021.240420600712 | 3021.240420600712 | a15cea9bfeb3f701 | a15cea9bfeb3f701 | 2026-12-02b | 2026-12-02b | ✓ |
| Numbers | `site.r1-feedback.priority.b_38_8` · `payload.sites.3.exposure.wildfire.residents_in_zone` | 4657.265488559423 | 4657.265488559423 | df2aaf62e49d2117 | df2aaf62e49d2117 | 2026-12-02b | 2026-12-02b | ✓ |
| Numbers | `site.r3-feedback.priority.b_-1860_-1496` · `payload.sites.4.values.greenness.mean` | 0.07507085801660257 | 0.07507085801660257 | affa4361ce5fa3fa | affa4361ce5fa3fa | 2026-12-02b | 2026-12-02b | ✓ |
| Numbers | `site.r1-feedback.priority.b_28_10` · `payload.sites.2.exposure.wildfire.residents_in_zone` | 3813.187190383169 | 3813.187190383169 | b6fdd775997c2e0c | b6fdd775997c2e0c | 2026-12-02b | 2026-12-02b | ✓ |
| Numbers | `site.r1-feedback.priority.b_31_8` · `payload.sites.2.exposure.wildfire.residents_in_zone` | 2730.6508387271165 | 2730.6508387271165 | ca4aa5d2bb00cffe | ca4aa5d2bb00cffe | 2026-12-02b | 2026-12-02b | ✓ |

10/10 sampled values matched exactly.

## Final PangeAI state

State ref `368a6db92de5190c`.
Receipts 87cacb2deb5030a4.
✓ 7 features and 1 housing blocks.
Housing residents in ledger 5357.375333528701. Echoed residents 5357.375333528701.
