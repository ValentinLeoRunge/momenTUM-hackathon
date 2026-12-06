# Baseline twin progress

- [x] 1. Repository, receipts and clock
- [x] 2. Boundary and eligibility
- [x] 3. Source data
- [x] 4. Web assets
- [ ] 5. Deployed terrain and buildings
- [ ] 6. Hazard switches
- [ ] 7. Reproducibility and live verification

## Known issues
Step 1 — DONE — initial push, clock and positive and negative receipt checks verified.
Step 2 — DONE with preview-area exception. Official preview geometry is smaller than the scoring polygon. Use official counts for scoring and mainland counts for raster QA.
Step 3 — DONE — mainland grid and all seven zone checks match the mainland check_city. Full-resolution source scene can be re-fetched from its receipt.
Step 4 — DONE — deterministic web assets, terrain decoding and palette verified. The uncompressed footprints exceed 30 MB; the browser uses the smaller gzip copy and retains every in-extent footprint.

Pages setup is blocked. The GitHub API confirms a private repo and push access without admin rights. Enabling workflow-based Pages returned HTTP 404. An admin has been asked to enable it. The workflow can also be dispatched manually after setup.
