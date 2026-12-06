"""Fine-tune four Sentinel U-Nets, calibrate on disjoint blocks, and score held-out pixels."""
import argparse
from pathlib import Path

import numpy as np
import rasterio
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_curve
import torch
from torch.nn import functional as F

from model import satellite as base
from model.advanced import imagery
from model.advanced.network import CLASSES, SentinelUNet

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / 'results'
N_FOLDS = 4
PATCH = 64
CORE = 64
HALO = 32
SEED = 42
THRESHOLD = .5


def targets(valid, affine, crs):
    _, mapping = base.labels(valid, affine, crs)
    with rasterio.open(base.LAND) as src:
        for kind, pos, neg in (('water', .8, .02), ('bare', .5, .02)):
            shares = base.warp_band(src, f'land_cover:{kind}', valid, affine, crs)
            mapping['water' if kind == 'water' else 'bare_ground'] = (shares >= pos, shares <= neg)
    return np.stack([np.where(pos, 1, np.where(neg, 0, -1)) for pos, neg in mapping.values()]).astype('int8')


def block_grid(shape):
    y, x = np.ogrid[:shape[0], :shape[1]]
    block_y, block_x = y // base.BLOCK, x // base.BLOCK
    folds = (3 * block_x + block_y) % N_FOLDS
    core = ((x % base.BLOCK >= base.BUFFER) & (x % base.BLOCK < base.BLOCK - base.BUFFER) &
            (y % base.BLOCK >= base.BUFFER) & (y % base.BLOCK < base.BLOCK - base.BUFFER))
    # Added 13% spatial calibration split independent from the test-fold coloring.
    cal = (block_x * 13 + block_y * 17 + block_x * block_y * 7) % 23 < 3
    return folds, core, cal


def masks(shape, valid, fold):
    folds, core, cal = block_grid(shape)
    pixels = valid & core
    return (pixels & (folds != fold) & ~cal, pixels & (folds != fold) & cal,
            pixels & (folds == fold))


def patches(target, train):
    candidates, pools = [], [[] for _ in CLASSES]
    for y in range(0, train.shape[0] - PATCH + 1, base.BLOCK):
        for x in range(0, train.shape[1] - PATCH + 1, base.BLOCK):
            for dy, dx in ((0, 0), (0, 32), (16, 16), (32, 0), (32, 32)):
                yy, xx = y + dy, x + dx
                use = train[yy:yy+PATCH, xx:xx+PATCH]
                if use.shape != (PATCH, PATCH) or use.sum() < 256:
                    continue
                t = target[:, yy:yy+PATCH, xx:xx+PATCH]
                positives = ((t == 1) & use).sum(axis=(1, 2))
                i = len(candidates)
                candidates.append((yy, xx))
                for k, count in enumerate(positives):
                    if count >= 12:
                        pools[k].append(i)
    if not candidates or any(not pool for pool in pools):
        raise ValueError(f'Not enough training patches by class: {[len(p) for p in pools]}')
    return candidates, pools


def minibatch(cube, target, train, coords, rng):
    inp, out = [], []
    for y, x in coords:
        a = cube[:, y:y+PATCH, x:x+PATCH]
        b = np.where(train[y:y+PATCH, x:x+PATCH], target[:, y:y+PATCH, x:x+PATCH], -1)
        k, flip = int(rng.integers(4)), rng.random() < .5
        a, b = (np.rot90(v, k, axes=(-2, -1)) for v in (a, b))
        if flip:
            a, b = a[..., ::-1], b[..., ::-1]
        gain = rng.uniform(.9, 1.1, (cube.shape[0], 1, 1)).astype(np.float32)
        inp.append(a * gain)
        out.append(b)
    return torch.from_numpy(np.stack(inp)), torch.from_numpy(np.stack(out))


def loss_fn(logits, y, class_weight):
    keep = y >= 0
    target = (y == 1).to(logits.dtype)
    weight = torch.where(target == 1, class_weight, 1) * keep
    bce = (F.binary_cross_entropy_with_logits(logits, target, reduction='none') * weight).sum() / weight.sum().clamp_min(1)
    prob = logits.sigmoid() * keep
    overlap = (prob * target).sum(dim=(0, 2, 3))
    denom = (prob + target).sum(dim=(0, 2, 3))
    present = target.sum(dim=(0, 2, 3)) > 0
    dice = (2 * overlap + 1) / (denom + 1)
    return bce + .25 * ((1 - dice) * present).sum() / present.sum().clamp_min(1)


def fit(cube, target, train, weights, fold, epochs, n_patches, batch):
    rng = np.random.default_rng(SEED + fold)
    torch.manual_seed(SEED + fold)
    model = SentinelUNet().to(memory_format=torch.channels_last)
    model.initialize_stem(weights)
    candidates, pools = patches(target, train)
    positive = (target[:, train] == 1).sum(axis=1)
    negative = (target[:, train] == 0).sum(axis=1)
    class_weight = torch.from_numpy(np.sqrt(negative / positive).clip(1, 12).astype(np.float32))[None, :, None, None]
    optimizer = torch.optim.AdamW(model.parameters(), lr=.002, weight_decay=.0001)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs, eta_min=.00015)
    curve = []
    model.train()
    for epoch in range(epochs):
        count = n_patches // (len(CLASSES) + 2)
        ids = np.concatenate([rng.integers(len(candidates), size=n_patches - count * len(CLASSES)),
                              *[rng.choice(pool, count, replace=True) for pool in pools]])
        rng.shuffle(ids)
        losses = []
        for start in range(0, len(ids), batch):
            x, y = minibatch(cube, target, train, [candidates[i] for i in ids[start:start+batch]], rng)
            optimizer.zero_grad(set_to_none=True)
            pred = model(x.contiguous(memory_format=torch.channels_last))
            loss = loss_fn(pred, y, class_weight)
            loss.backward()
            optimizer.step()
            losses.append(float(loss.detach()))
        curve.append(float(np.mean(losses)))
        schedule.step()
        print(f'fold {fold + 1}/{N_FOLDS}, epoch {epoch + 1:02d}/{epochs}: loss={curve[-1]:.4f}', flush=True)
    return model, curve, positive.tolist(), negative.tolist()


@torch.inference_mode()
def logits_map(model, cube, use, batch=12):
    model.eval()
    h, w = use.shape
    pad_h, pad_w = (-h) % CORE, (-w) % CORE
    padded = np.pad(cube, ((0, 0), (HALO, HALO + pad_h), (HALO, HALO + pad_w)), mode='edge')
    job = [(y, x) for y in range(0, h, CORE) for x in range(0, w, CORE)
           if use[y:y+CORE, x:x+CORE].any()]
    output = np.zeros((len(CLASSES), h, w), dtype=np.float32)
    side = CORE + 2 * HALO
    for start in range(0, len(job), batch):
        coords = job[start:start+batch]
        tile = np.stack([padded[:, y:y+side, x:x+side] for y, x in coords])
        logits = model(torch.from_numpy(tile).contiguous(memory_format=torch.channels_last)).numpy()
        for pred, (y, x) in zip(logits, coords):
            hh, ww = min(CORE, h-y), min(CORE, w-x)
            output[:, y:y+hh, x:x+ww] = pred[:, HALO:HALO+hh, HALO:HALO+ww]
    return output


@torch.inference_mode()
def block_logits(model, cube, use, batch=12):
    model.eval()
    h, w = use.shape
    n = base.BLOCK
    padded = np.pad(cube, ((0, 0), (0, (-h) % n), (0, (-w) % n)), mode='edge')
    job = [(y, x) for y in range(0, h, n) for x in range(0, w, n) if use[y:y+n, x:x+n].any()]
    output = np.zeros((len(CLASSES), h, w), dtype=np.float32)
    for start in range(0, len(job), batch):
        coords = job[start:start+batch]
        chunks = np.stack([padded[:, y:y+n, x:x+n] for y, x in coords])
        scores = model(torch.from_numpy(chunks).contiguous(memory_format=torch.channels_last)).numpy()
        for pred, (y, x) in zip(scores, coords):
            hh, ww = min(n, h-y), min(n, w-x)
            output[:, y:y+hh, x:x+ww] = pred[:, :hh, :ww]
    return output


def calibrate(log, lab):
    calibrations = []
    for logits, y in zip(log, lab):
        keep = y >= 0
        if len(np.unique(y[keep])) != 2:
            raise ValueError('Each calibration head requires both classes')
        fit = LogisticRegression(solver='lbfgs').fit(logits[keep, None], y[keep])
        calibrations.append([float(fit.coef_[0, 0]), float(fit.intercept_[0])])
    return calibrations


def probabilities(logits, calibration):
    return np.stack([expit(arr * a + b) for arr, (a, b) in zip(logits, calibration)])


def operating_threshold(y, p):
    keep = y >= 0
    precision, recall, thresholds = precision_recall_curve(y[keep], p[keep])
    f1 = 2 * precision[:-1] * recall[:-1] / np.maximum(precision[:-1] + recall[:-1], 1e-12)
    return float(thresholds[len(f1) - np.argmax(f1[::-1]) - 1])


def binary_metrics(y, p, raw=None, operating=None):
    use = y >= 0
    mask = y[use] == 1
    div = lambda a, b: a / b if b else 0.

    def derived(which):
        tp, fp, fn, tn = (int(m.sum()) for m in (mask & which, ~mask & which, mask & ~which, ~mask & ~which))
        return dict(iou=div(tp, tp+fp+fn), f1=div(2*tp, 2*tp+fp+fn), precision=div(tp, tp+fp),
                    recall=div(tp, tp+fn), confusion=[[tn, fp], [fn, tp]])

    result = dict(labeled=int(use.sum()), positives=int(mask.sum()), prevalence=float(mask.mean()),
                  ap=float(average_precision_score(mask, p[use])), brier=float(np.mean((p[use]-mask)**2)),
                  ece=ece(p[use], mask), **derived(p[use] >= THRESHOLD))
    if operating is not None:
        result['calibration_operating_point'] = derived(operating[use])
    if raw is not None:
        raw = raw[use]
        result.update(raw_brier=float(np.mean((raw-mask)**2)), raw_ece=ece(raw, mask))
    return result


def ece(p, labels):
    edges = np.minimum((p * 10).astype(int), 9)
    total = len(p)
    return float(sum(np.abs(p[edges == i].mean() - labels[edges == i].mean()) * ((edges == i).sum() / total)
                     for i in range(10) if (edges == i).any()))


def configs(cache, output, threads):
    cache.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(threads)
    torch.set_num_interop_threads(1)


def run(cache, output, epochs, n_patches, batch, threads, resume):
    configs(cache, output, threads)
    valid, tx, crs = imagery.grid()
    cube, scl, usable, _, current = imagery.scene(cache, base.SCENE, valid.shape, tx, crs)
    clear = valid & usable & np.isin(scl, imagery.CLEAR)
    y = targets(clear, tx, crs)
    ssl = imagery.ssl_file(cache)
    members = []
    labels, calibrated, uncalibrated, classified = [], [], [], []
    for fold in range(N_FOLDS):
        fit_mask, calibration, held = masks(valid.shape, clear, fold)
        checkpoint = output / f'fold-{fold + 1}.pt'
        record_file = cache / f'fold-{fold + 1}-metrics.json'
        if resume and checkpoint.exists() and record_file.exists():
            bundle = torch.load(checkpoint, map_location='cpu', weights_only=True)
            model = SentinelUNet().to(memory_format=torch.channels_last)
            model.load_state_dict(bundle['state'])
            record = base.read_json(record_file)
            print(f'Loaded fold {fold + 1} checkpoint', flush=True)
        else:
            model, curve, pos, neg = fit(cube, y, fit_mask, ssl, fold, epochs, n_patches, batch)
            record = dict(loss=curve, fold=fold + 1, fitting_pixels=int(fit_mask.sum()),
                          calibration_pixels=int(calibration.sum()), test_pixels=int(held.sum()),
                          training_class_positives=dict(zip(CLASSES, pos)), training_class_negatives=dict(zip(CLASSES, neg)))
        logits = block_logits(model, cube, calibration | held)
        raw = expit(logits[:, held])
        scaling = calibrate(logits[:, calibration], y[:, calibration])
        prob = probabilities(logits[:, held], scaling)
        cal_prob = probabilities(logits[:, calibration], scaling)
        thresholds = [operating_threshold(y[i, calibration], cal_prob[i]) for i in range(len(CLASSES))]
        classified_fold = prob >= np.asarray(thresholds)[:, None]
        del logits
        record['classes'] = {name: binary_metrics(y[i, held], prob[i], raw[i], classified_fold[i])
                             for i, name in enumerate(CLASSES)}
        record['platt'] = {name: pars for name, pars in zip(CLASSES, scaling)}
        record['calibration_thresholds'] = dict(zip(CLASSES, thresholds))
        print(f"fold {fold + 1} AP: " + ', '.join(f"{k}={v['ap']:.4f}" for k, v in record['classes'].items()), flush=True)
        torch.save(dict(state=model.state_dict(), calibration=scaling), checkpoint)
        base.write_json(record_file, record)
        members.append(record)
        labels.append(y[:, held])
        calibrated.append(prob)
        uncalibrated.append(raw)
        classified.append(classified_fold)
    all_y, all_p, all_r, all_c = [np.concatenate(e, axis=1) for e in (labels, calibrated, uncalibrated, classified)]
    aggregate = {name: binary_metrics(all_y[i], all_p[i], all_r[i], all_c[i]) for i, name in enumerate(CLASSES)}
    _, _, comparison = masks(valid.shape, clear, 0)
    previous = base.HERE / 'results/predictions.tif'
    with rasterio.open(previous) as src:
        if src.shape != valid.shape or src.transform != tx or src.crs != crs:
            raise ValueError('First-version raster and segmentation grid are not aligned')
        old = src.read()[:, comparison].astype(np.float32) / 100
    same_fold = {name: dict(v1=binary_metrics(labels[0][i], old[i]),
                            v2=members[0]['classes'][name]) for i, name in enumerate(base.CLASSES)}
    n_params = sum(p.numel() for p in model.parameters())
    doc = dict(current_scene=current, epochs=epochs, patches_per_epoch=n_patches, batch_size=batch, seed=SEED,
               parameters=n_params, torch=torch.__version__, clear_pixels=int(clear.sum()),
               model='SSL4EO-S12 stem + compact U-Net, multi-label heads', fold_count=N_FOLDS,
               block_pixels=base.BLOCK, buffer_pixels=base.BUFFER, fold_metrics=members,
               pooled_oof=aggregate, same_holdout_comparison=same_fold,
               sources={'labels': ['data/raw/buildings.geojson', 'data/raw/grid_100m.tif',
                                   'data/derived/mainland_land_100m.tif'], 'baseline': str(previous.relative_to(base.ROOT)),
                        'pretrained_stem': {'url': imagery.SSL_URL, 'sha256': imagery.SSL_SHA}})
    base.write_json(output / 'metrics.json', doc)
    print(f'Trained {N_FOLDS} spatial folds ({n_params:,} parameters each); metrics in {output}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=imagery.CACHE)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--epochs', type=int, default=16)
    parser.add_argument('--patches', type=int, default=480)
    parser.add_argument('--batch', type=int, default=16)
    parser.add_argument('--threads', type=int, default=3)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    run(args.cache, args.output, args.epochs, args.patches, args.batch, args.threads, args.resume)
