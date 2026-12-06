# Boundary decision

Official scoring boundary `3f0ba727d07dd132` (receipt `636d7db8eb25ea4e`) includes 264,393 residents. The rendered mainland preview `c9c863ce72a68c5c` (receipt `4c83095579f0045e`) includes 165,154. Official cover is 58.29%. The preview cuts through developed land. The map uses the mainland extent, and every city counter refers to the full official comuna. The official display outline is also a simplified preview.

| Hazard | Official residents in zone |
|---|---:|
| flood_river | 102 |
| flood_coast | 294 |
| quake_pga | 264,362 |
| liquefaction | 0 |
| landslide | 140,655 |
| wildfire | 193,467 |
| hot_days | 0 |

The input scene supplies the dim surrounding map. All overlays and building tags are clipped to the mainland preview. Bookmarks point to the most populated qualifying grid cells in distinct mapped areas, with a western-sector view. They use descriptive labels because the export does not establish named neighborhood boundaries. Coastal shading uses the returned zone fraction. The offshore water level is available from the city receipt; the export contains no per-cell coastal depth.

## Utopia chat groundwork

Phase two starts from the existing phase-one atlas. There are no earlier U-phase checkpoints to migrate. Keep regression fixtures under `tests/fixtures/` so the public picker cannot display synthetic data. The regression runner uses xdist's file-level scheduling because the baseline determinism test rebuilds GIS assets shared by the other tests in that file. The current GitHub Pages destination returned HTTP 404 during the phase-two preflight.
