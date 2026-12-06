# Multispectral Valparaíso Hazard Atlas

**Judge submission:** [finds.geojson](results/finds.geojson) is the only sampling pool. The [GitHub judge gallery](JUDGES.md) shows the same finds. Download and open the [offline map](results/judge.html) to switch dates, toggle PangeAI hazard layers and inspect the aligned chips. The [original RGB model](../README.md) is a baseline, not a second submission.

## Results: buildings first

Building AP was **0.642** on spatially held-out pixels, with **0.554 precision** and **0.754 recall** at the calibration-selected operating points. The RGB baseline's building precision at 0.5 was **0.364** on the common clear holdout (different operating point). These metrics measure agreement with weak labels from Overture, GHSL and land cover, not ground truth or the accuracy of the shortlisted polygons.

## Headline finding

**New and unmapped, April 2019–May 2026.** We excluded every cell touched by a checked-in Overture footprint, including already-mapped new construction. In the paired, held-out coverage below, the team's AI agent saw new buildings or settlement in **8 of 15** candidate clusters (**53.3%; Wilson 95% interval 30.1%–75.2%**). The seeded draw covered all 15 eligible clusters; unclear cases counted as not confirmed. This was a two-date visual audit, not field truth.

| Hazard | Held-out zone screened | Raw candidate area | Audit-adjusted area (95% range) | Audit-adjusted home equivalents (95% range) |
| --- | ---: | ---: | ---: | ---: |
| Wildfire | 52.6% (945,760 / 1,797,028 cells) | 19.33 ha | 10.31 ha (5.82–14.53) | 441 (249–622) |
| Landslide | 49.8% (672,958 / 1,350,700 cells) | 6.27 ha | 3.34 ha (1.89–4.71) | 132 (75–186) |

![Map of candidate cells in wildfire and landslide zones](results/headline.png)

The adjustment applies the same cluster-level confirmation share to both zones, not a measured pixel-level precision. The Wilson range is a binomial reference, not uncertainty about the labels of this fully reviewed pool or all sources of error. The home-equivalent scenario applies median GHSL building coverage for settled areas in each zone and divides by the median Overture footprint. It is **not a count of actual homes**, permits, or missing official records. Zones overlap; do not add the figures or extrapolate them to the whole zones.

See the [judge gallery](JUDGES.md#headline-finding), [audit labels and chips](results/audit.csv), [montage](results/audit_montage.png), and [results and receipts](results/headline.json). The headline analysis is separate from the canonical judge finds.

## Architecture

Four compact U-Nets each segment the same mainland scene on its native 10 m grid. Only the first convolution and its batch normalization were initialized from [TorchGeo's SSL4EO-S12 ResNet-18 MoCo weights](https://huggingface.co/torchgeo/resnet18_sentinel2_all_moco); the rest was trained locally from scratch. The first layer was updated during training after its input kernel was projected onto the ten available Sentinel-2 bands. Each model has 163,669 trainable parameters and uses NDVI/NDBI inputs in a full-resolution detail branch. Masked weighted binary cross-entropy plus soft Dice learns five independent targets that can overlap.

| Target | Weak labels already in this checkout |
|---|---|
| Building | PangeAI/Overture building footprint coverage rasterized to 2.5 m and averaged to 10 m |
| Populated built-up | Joint GHSL population and built-surface thresholds, 100 m export |
| Vegetated land | Combined PangeAI land-cover class shares, 100 m export |
| Water and bare ground | Separate unambiguous positive/negative land-cover shares, 100 m export |

Training features and inference use optical imagery only; there are no coordinates, hazard rasters, footprints or population in the input tensor. PangeAI rasters provide supervision and the post-inference hazard intersection. The archive scene, **14 Apr 2019**, and current scene, **2 May 2026**, use the same Sentinel tile and a common 10 m grid. We use the per-band scale and do not reapply the BOA offset when Earth Search indicates that the COGs already include it; see [Earth Search's reported offset inconsistency](https://github.com/Element84/earth-search/issues/66). The bands acquired at 20 m are bilinearly resampled, not super-resolved. Sentinel Scene Classification masks cloud, shadow and other unsuitable pixels; the temporal pass also excludes dark/terrain-shadow class 2.

## Spatial validation and calibration

Four-fold blocked cross-validation holds out complete 960 m blocks; fitting and evaluation image patches remain inside their own blocks, and each core has a 110 m exclusion at its edges. Platt scaling and operating-point threshold selection use other blocks disjoint from both fitting and the held-out fold. The table pools exactly one held-out prediction for each included pixel and label. Operating-point IoU uses fold/class thresholds selected by F1 on calibration blocks only; `metrics.json` also reports fixed 0.5 results, raw and calibrated Brier/ECE, support and confusion counts.

| Label | Pooled OOF AP | OOF IoU at calibrated operating point | Raw → calibrated ECE |
|---|---:|---:|---:|
| Building | 0.642 | 0.469 | 0.0531 → 0.0063 |
| Populated built-up | 0.980 | 0.847 | 0.0240 → 0.0095 |
| Vegetated land | 0.9992 | 0.987 | 0.0118 → 0.0054 |
| Water | 0.326 | 0.076 | 0.0173 → 0.0017 |
| Bare ground | 0.454 | 0.286 | 0.0373 → 0.0043 |

On the **same clear pixels of the original RGB holdout**, building AP improved **0.616 → 0.650**, populated built-up **0.909 → 0.971**, and vegetated land **0.9997 → 0.9999**. This compares with the quantized v1 score raster, not the original rounded headline figures. Water and bare ground underperform the other targets, especially water at the selected operating point. These are pixel metrics against a single city's label proxies, not evidence of transfer to another city, date or sensor.

![Training loss by spatial fold and held-out confusion by class](results/diagnostics.png)

## From imagery to hazard finds

1. **Score only held-out pixels.** Each pixel is scored by the single fold model that used neither that block's imagery nor its labels for fitting or calibration. We assemble all four folds into one mosaic before polygonizing. The 110 m validation margins on both sides of a block boundary remain unscored, so an outline can stop at a straight edge even when development continues. The rasters store the mean and spread of eight dropout passes. Calibrated scores can saturate, so a small spread does not tell us how likely the prediction is to be right. We retain it as an internal screen, not as a per-find uncertainty estimate. The metrics table reports deterministic fold predictions before this screen.
2. **Detect change.** On paired clear imagery, combine a predicted transition from vegetation or bare ground to built-up, or from vegetation to bare ground near development, with NDVI/NDBI corroboration and water exclusion. Pair the dropout settings between dates. These evidence scores are **not probabilities** or proof of active construction. Seasons, shadows or earthworks can mimic development, and the exact date of any change is unknown.
3. **Screen and group eligible land pixels.** Exclude water flagged by either scene's classification or spectral indices, or by the checked-in land-cover export. Each 10 m pixel still needs a score **≥0.9** and dropout spread **<0.1**, and a find needs **≥30** eligible pixels. Group nearby building or change support by dilating by two pixels and then removing all added cells. For populated areas, clip to low-vegetation image support and reject connected components that touch a validation tile margin. For vegetated open space, require nearby developed support on all four sides. These outlines are not parcel or neighbourhood boundaries; open space is not verified park use, and built-up is not proof of habitability.
4. **Intersect hazards and inspect evidence.** Require local hazard overlap, prefer qualifying flood and landslide zones as primary, and rank by mean score × zoned fraction × a documented editorial priority, not comparable hazard severity. Wildfire covers **61.7%** of the mainland grid, landslide **46.4%**, and quake shaking almost all of it; overlap alone is not strong evidence. The shortlist reserves space for buildings and limits vegetated open-space entries without easing the gates. See [receipts](results/receipts.json) for coverage counts and the selection rules.

Inputs and every output-number group are linked to processing steps and source files in [receipts.json](results/receipts.json), including each imagery asset URL, acquisition date, scale/offset and crop checksum. Hazard metadata and licence notes also live in the [baseline catalogue](../../docs/layers.md).

## Run on CPU

From the repository root with Python **3.12** (pinned in `.python-version`; install through [python.org](https://www.python.org/downloads/) or a version manager such as pyenv):

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r model/advanced/requirements.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3 python -m model.advanced.train
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3 python -m model.advanced.publish
python -m pytest -q tests/test_satellite.py tests/test_advanced_satellite.py
```

On Linux, use `--extra-index-url https://download.pytorch.org/whl/cpu` for the CPU wheel. `train` ranges the needed crop from public COGs and downloads the checksum-verified SSL4EO weights into ignored `cache/`; `publish` ranges the historical crop. The included four fold checkpoints let you run only `publish` to regenerate the final products without training or downloading pretrained weights. No PangeAI credentials or external label sources are used. If missing, the original public RGB scene is automatically fetched and checked against its receipt to recreate the reference grid.

To run just the two satellite test suites without installing Python on your Mac or Linux host, start Docker and run these commands from the repository root. Docker provides Python 3.12 and mounts the checkout read-only:

```sh
docker build -f model/advanced/Dockerfile -t momentum-satellite-tests .
docker run --rm -v "$PWD:/repo:ro" momentum-satellite-tests
```

| Included file | What it is |
|---|---|
| `results/fold-{1,2,3,4}.pt` | Trained state dictionaries and fitted calibration coefficients |
| [`results/metrics.json`](results/metrics.json), [`results/diagnostics.png`](results/diagnostics.png) | Spatial validation, calibration, baseline comparison, learning curves and confusion figure |
| [`results/segmentation.tif`](results/segmentation.tif), [`results/change.tif`](results/change.tif) | GeoTIFF score means and dropout screen values; stored as uint16 with scale `0.0001`, nodata `65535` |
| [`results/finds.geojson`](results/finds.geojson), `results/chips/`, [`results/judge.html`](results/judge.html) | Polygon inspection data, three-panel thumbnails and interactive offline atlas |
| [`results/receipts.json`](results/receipts.json) | PangeAI, Sentinel and training provenance and numeric processing steps |
