# Multispectral Valparaíso Hazard Atlas

**[Open the judge map](results/judge.html)** in a browser. Open the downloaded file directly if a source-code host shows HTML as text. The map is self-contained: switch between the two dates, toggle PangeAI hazard layers, and click a map marker or find card to inspect the aligned chips, uncertainty and source bands. The [original RGB model](../README.md) remains available and unchanged in behavior.

## What was fine-tuned

Four compact U-Nets each segment the same mainland scene on its native 10 m grid. The encoder stem transfers `conv1` and its batch normalization from [TorchGeo's ResNet-18 MoCo model](https://huggingface.co/torchgeo/resnet18_sentinel2_all_moco), self-supervised on SSL4EO-S12. Its input kernel is projected onto the ten available Sentinel-2 bands in the correct spectral order and the stem is then updated during training. The decoder and a full-resolution detail branch (including NDVI and NDBI) are learned locally. Each member has 163,669 trainable parameters. Skip connections preserve detail; masked weighted binary cross-entropy plus soft Dice learns five independent targets that can overlap.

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

1. **Predict and quantify spread.** Run every fold model on both scenes. The segmentation GeoTIFF stores the ensemble mean calibrated label score and between-member standard deviation for each target. This is model disagreement, not a confidence interval or evidence of real-world safety.
2. **Detect change.** Within pixels clear in both scenes, combine model transitions from vegetated or bare ground to built-up, or from vegetation to bare ground near existing development, with explicit NDVI/NDBI corroboration and water exclusion. Apply the rules per paired model, then aggregate. The values are evidence scores, **not probabilities** or proof of active construction. Seasonal conditions, shadows or earthworks can mimic development, and the date of a detected change is unknown.
3. **Find compact regions.** A park-like candidate is a small vegetation segment in an imagery-predicted built-up neighborhood, not a verified park. Populated built-up is likewise a proxy, not a judgement of habitability. Polygonize connected native pixels, clip to the checkout’s mainland boundary, require a local hazard, and rank by mean class/evidence score × primary hazard overlap × a disclosed display-priority weight. Weights are editorial, not physically comparable hazard severity. The shortlist favors spatial and category/hazard diversity, not just the global top score.
4. **Inspect evidence.** Each GeoJSON feature carries its geometry, area, uncertainty, per-hazard crossed-pixel counts and source band/receipt. Pair the left and middle chips for 2019/2026, then use the right chip for the prediction and primary hazard overlay. Native hazard resolution remains coarser than imagery; neither the polygon edges nor the hazard intersection are parcel-level surveys. The deployment finds use the ensemble and are not the out-of-fold validation set.

Inputs and every output-number group are linked to processing steps and source files in [receipts.json](results/receipts.json), including each imagery asset URL, acquisition date, scale/offset and crop checksum. Hazard metadata and licence notes also live in the [baseline catalogue](../../docs/layers.md).

## Run on CPU

From the repository root with Python 3.10–3.13 (tested on Python 3.10/Linux):

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r model/advanced/requirements.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3 python -m model.advanced.train
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3 python -m model.advanced.publish
pytest -q tests/test_satellite.py tests/test_advanced_satellite.py
```

On Linux, use `--extra-index-url https://download.pytorch.org/whl/cpu` for the CPU wheel. `train` ranges the needed crop from public COGs and downloads the checksum-verified SSL4EO weights into ignored `cache/`; `publish` ranges the historical crop. The included four fold checkpoints let you run only `publish` to regenerate the final products without training or downloading pretrained weights. No PangeAI credentials or external label sources are used. If missing, the original public RGB scene is automatically fetched and checked against its receipt to recreate the reference grid.

| Included file | What it is |
|---|---|
| `results/fold-{1,2,3,4}.pt` | Fine-tuned state dictionaries and fitted calibration coefficients |
| [`results/metrics.json`](results/metrics.json), [`results/diagnostics.png`](results/diagnostics.png) | Spatial validation, calibration, baseline comparison, learning curves and confusion figure |
| [`results/segmentation.tif`](results/segmentation.tif), [`results/change.tif`](results/change.tif) | GeoTIFF means and uncertainty; stored as uint16 with scale `0.0001`, nodata `65535` |
| [`results/finds.geojson`](results/finds.geojson), `results/chips/`, [`results/judge.html`](results/judge.html) | Polygon inspection data, three-panel thumbnails and interactive offline atlas |
| [`results/receipts.json`](results/receipts.json) | PangeAI, Sentinel and training provenance and numeric processing steps |
