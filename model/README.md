# Valparaíso satellite hazard-zone detector

This is the original CPU-light RGB baseline. For the upgraded multispectral ensemble, polygon finds and offline map, see the [advanced model](advanced/README.md).

Open [the judge’s ten](results/JUDGES.md) to compare the model’s building detections with the original imagery and the PangeAI hazard masks. The [point layer](results/finds.geojson) includes each score, coordinate, applicable hazard shares and the source bands behind them. In a GIS, load it alongside [the mainland score raster](results/predictions.tif).

## What the model learns

The only model inputs are RGB and local texture/color features from the 10 m Copernicus Sentinel-2 scene `S2C_19HBD_20260502_0_L2A`, acquired 2 May 2026. Its public Earth Search asset is byte-for-byte identical to `data/raw/s2_scene.tif`, the PangeAI `find_scenes` download (`4a3169afb1d4b30c`). The detector uses a CPU-sized multilayer perceptron pretrained on high/low GHSL built-surface labels. Three copies of that checkpoint are then fine-tuned for separate overlapping targets:

| Score raster band | Supervision from the checkout | Meaning |
|---|---|---|
| `building` | `data/raw/buildings.geojson`, PangeAI/Overture receipt `26f30003a3196c53` | About 19% or more of the 10 m pixel is covered by a mapped building footprint. This is not an individual-roof polygon. |
| `populated_built_area` | Population and built-surface bands in `data/raw/grid_100m.tif`, receipt `33d1ea00d4d6a439` | Proxy for existing residential activity, not a claim that a location is safe or liveable. |
| `vegetated_land` | Land-cover share bands in `data/derived/mainland_land_100m.tif`, receipt `104b936a25f56717` | Vegetated land, not necessarily a park or publicly accessible open space. |

The local PangeAI exports don't provide supervised labels for **existing construction sites** or **parks as a land use**, so the detector does not claim to identify either. Coverage is the checkout’s PangeAI mainland preview, not the full official municipality (which also includes offshore islands). Land-cover and population baselines can predate the scene.

After imagery scoring, the pipeline intersects held-out pixel centres with the exported PangeAI worst-case zone-share grids. It uses the same 0.5 cutoff and 20 m coastal/wildfire and 100 m other hazard exports as the twin. These are coarse screening zones, not surveyed hazard boundaries. The first ten examples use a strict building score cutoff of 0.995, are separated by at least 200 m, and prioritize variety across local hazards that have sufficiently strong detections. Ranking uses only model score and hazard overlap, not the labels. The judge sheet includes unmarked RGB on the left and the primary hazard plus the detected pixel on the right. Additional entries are exploratory.

## Evaluation and receipts

Validation holds out one quarter of the alternating 960 m spatial blocks. An edge buffer on both sides of the split keeps nearby image patches and 100 m label cells from spilling across it. [Metrics](results/metrics.json) contain average precision both before and after fine-tuning, per-class precision/recall/F1 at a model score of 0.5, and label counts. This measures agreement with held-out weak labels within one scene, not performance on a different city, date or sensor, nor the accuracy of the selected judge examples. Scores are not calibrated probabilities.

| Held-out target | Pretrained AP | Fine-tuned AP | Precision at 0.5 | Recall at 0.5 |
|---|---:|---:|---:|---:|
| Building | 0.495 | 0.631 | 0.366 | 0.923 |
| Populated built area | 0.893 | 0.918 | 0.756 | 0.928 |
| Vegetated land | 0.882 | 0.9998 | 0.999 | 0.979 |

[Model receipts](results/receipts.json) trace the reported counts, class metrics, detection coordinates/scores and hazard-share values to files and processing steps. Each hazard record in the GeoJSON includes its own `source_file`, `source_band` and `source_call_id`. Consult [the baseline layer catalogue](../docs/layers.md) for hazard definitions and data attribution.

## Reproduce locally

From the repo root with Python 3.10–3.13 (tested with 3.10):

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r model/requirements.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python model/satellite.py
pytest -q tests/test_satellite.py
```

No PangeAI credentials are needed. If the scene is absent, the script downloads the public COG (~279 MB) and checks it against the original SHA-256 receipt. The other inputs are already in the checkout. With the bundled checkpoint, pass `--predict-only` to regenerate the score raster, hazard finds, receipts and chips without retraining. Load only the trusted bundled or locally trained Joblib checkpoint.

`results/checkpoint.joblib` contains the scaler and three fine-tuned heads. `results/predictions.tif` stores native-grid scores from 0 to 100 (255 is nodata); each band is independent. `results/finds.geojson`, `results/chips/` and `results/JUDGES.md` are the judging outputs. `results/metrics.json` and `results/receipts.json` document evaluation and provenance.
