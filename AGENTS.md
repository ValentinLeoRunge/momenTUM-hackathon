# Collaboration and city design decisions

Max requires discussion before implementing future city or product changes. Present the proposed changes, the reason for each, the exact location in the city, supporting evidence, tradeoffs, and uncertainties. Wait for Max's agreement on the scope before implementing it. Do not treat a broad priority as approval of a detailed design.

Record each agreed decision in `docs/decisions.md`: the problem, alternatives considered, chosen change and location, rationale, evidence, limitations, approval status, and validation results. Distinguish user decisions from agent proposals and retrospective explanations. Keep `CHAT.md` updated with a short handoff pointing to the decision record.

All city additions must be visible and inspectable in the twin. Their complete footprints, every rendered structure and map markers must remain inside BOTH the detailed official Valparaíso boundary and the fixed shown boundary (`twin/public/data/baseline/extent.geojson`). Max explicitly chose to keep this shown boundary fixed: redesign or remove excluded features; do not expand the outline to accommodate them. Distinguish measured effects from design targets.
