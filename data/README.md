# Valparaíso evidence

| File | Contents |
|---|---|
| [City baseline and housing polygons](pangeai/valparaiso/baseline-and-homes.json) | Official municipality check (`636d7db8eb25ea4e`) and both pages of the final twelve housing polygons (`e920bfad8874c88d`, `01294c9625ea9242`). Includes tool arguments and responses. |
| [Neighborhood samples](pangeai/valparaiso/housing-sites.json) | Points, roughly 300 m squares around plazas, and smaller Waddington quadrants. A point can miss exposure elsewhere in its block. |
| [Offshore buoy sample](pangeai/valparaiso/offshore-site.json) | One example west of Punta Ángeles (`36cd060eaa30fad8`), flagged outside the judged boundary. The query supplies no estimate of wave energy output. |
| [Prior call log](call_log.jsonl) | Earlier project queries and results. Paths in historical log entries describe the checkout at the time of the call. |

For the judged baseline use municipality ref `3f0ba727d07dd132`. The prototype's mainland grid used a different mask and aggregation. Keep those population totals separate in charts and captions. The [city plan](../docs/city-plan.md) records which comparison to use.
