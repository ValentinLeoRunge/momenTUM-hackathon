# Valparaíso · where the project stands

The product is the finished city under the same worst-case scenarios as today. The budget is unlimited. Every resident stays within the judged municipal boundary. Housing can expand onto suitable terraces while the team tracks the change in developed area. The waterfront should still feel like Valparaíso: open beach at Las Torpederas, working fishing access at Caleta Portales, and routes from the port to the hills.

## What we know

PangeAI counts 264,393 residents. About 193,467 live in its wildfire zone, 140,655 in its landslide zone and 264,362 in its shaking zone. These three hazards clear the eligibility threshold. The toolkit also counts 294 residents in its coastal flood zone and 102 in its river flood zone. These figures describe residents at home; people at work or at the beach need their own evacuation assessment. Hazard zones overlap. [Official response and site checks](../data/pangeai/valparaiso/baseline-and-homes.json)

The previous prototype held its own mainland raster population fixed at 264,473 and allocated new homes for 100,415 people. Within that scenario, wildfire exposure fell from 193,593 to 94,453 and landslide exposure from 140,706 to 41,562. Compare before and after within the same raster. These are modeled changes in residential exposure. Estimating deaths prevented would require a mortality model. [Historical model output](https://github.com/ValentinLeoRunge/momenTUM-hackathon/blob/49cbacc76c25d6c60661a7c6aed3d4bafcddf4a0/data/plan_summary.json)

All twelve submitted housing polygons fall inside the judged boundary, outside the mapped wildfire, landslide, coastal and river flood zones, and inside the earthquake shaking zone. Capacity still needs reconciliation: the two district polygons assign 45,636 residents and the ten infill polygons add 53,623. That accounts for 99,259 of the 100,415 moves in the raster model, leaving 1,156 to trace before claiming full coverage in the submitted shapes. Landslide classes cover 1 km cells, and new construction could itself change the mapped wildland–urban interface. [Housing receipts](../data/README.md)

## Improvements for the finished city

| Priority | Design direction | What a contributor can verify |
|---|---|---|
| 1 · Homes and ravines | Add housing on suitable terraces and within existing neighborhoods. Keep ravine floors open for runoff, sediment management and maintenance. Put recreation on higher edges and keep replacement homes close to schools and markets. | Balance every relocated resident in the final polygons. Report exposure by hazard and the change in travel distance to everyday services. |
| 2 · Daily travel and evacuation | Connect hillside neighborhoods with accessible cable cars, buses and independent walking routes. Give the port and beaches signed routes to higher ground. | Trace journeys with the cable car offline and a bridge closed. Check slopes and gates. Compare tsunami routes to the [official evacuation map](https://bibliogrd.senapred.gob.cl/handle/1671/9094). PangeAI’s coastal layer models storm tide and sea-level rise. |
| 3 · Fire and smoke | Manage vegetation where homes meet wildland, provide distributed firefighting water and make filtered-air rooms accessible in neighborhood facilities. Prefer local water points over a continuous moat. | Measure access to independent water sources and shelters during a power outage. A reservoir needs a guaranteed firefighting reserve. |
| 4 · Earthquakes and essential services | Pair seismic upgrades with independent electricity, water and communications at clinics, shelters and pump stations. Prioritize rooftop solar and storage. | Pick a clinic, identify its critical loads, and calculate hours of service from usable storage and water reserves. |
| 5 · Waterfront and energy | Preserve dry beach width, views and fishing access. Place dunes where the shore profile allows. Integrate wave energy into the harbor mole if local conditions support it. Keep hillside pumped storage as an option. | Source wave and sediment data before claiming energy yield or coastal protection. The sampled offshore buoy lies outside the judged boundary. A screened hillside profile has 415 m of relief but both endpoints are in a mapped landslide zone (receipt `4b24e6f33e51d62a`). |

## Delivery priorities

1. Agree on the final housing polygons and reconcile the population totals. Publish the per-hazard comparison and its inputs.
2. Select one hillside neighborhood, one clinic and one beach-to-safety route for detailed access and outage checks.
3. Publish the final boundary, plan geometries, runnable twin, receipt-backed project panels and film. Link each from the root README.

## Design discussions

The five PangeAI chats give design advice and proposed metrics. Their targets still need local validation: [housing and ravines](https://app.pangeai.com/chat/nphz2zog4ptx2rf0knd10xqf), [access and evacuation](https://app.pangeai.com/chat/wnedoo6mvf9fnleohi43sca8), [fire and water](https://app.pangeai.com/chat/d7c57ovy8km63765ot7bev7y), [coast and marine energy](https://app.pangeai.com/chat/cxj429x3ixgrkh250bevzy3s), [clinics and energy](https://app.pangeai.com/chat/fsizidv4kmxghfmpbhlm90wd).
