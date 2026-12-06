"""Reproduce the cluster sample and evidence for the new-and-unmapped visual audit."""
import csv
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import find_objects

SEED = 64831
SAMPLE_SIZE = 50
LABELS_FILE = Path(__file__).with_name('audit_labels.csv')
LABELS = ('new_buildings', 'road', 'earthwork_or_bare_ground', 'false_positive', 'unclear')
Z_95 = 1.959963984540054


def wilson(successes, total):
    p = successes / total
    z2 = Z_95 ** 2
    center = (p + z2 / (2 * total)) / (1 + z2 / total)
    radius = Z_95 * math.sqrt(p * (1 - p) / total + z2 / (4 * total ** 2)) / (1 + z2 / total)
    return max(0., center - radius), min(1., center + radius)


def sample_clusters(groups, zones):
    frame = np.unique(groups[zones['wildfire'] | zones['landslide']])
    frame = frame[frame != 0]
    sample = np.random.default_rng(SEED).choice(frame, size=min(SAMPLE_SIZE, len(frame)), replace=False)
    return sample, len(frame)


def chip(path, slices, support, images, clear):
    ys, xs = slices
    h, w = support.shape
    span = max(36, max(ys.stop - ys.start, xs.stop - xs.start) + 16)
    width, height = min(span, w), min(span, h)
    y = max(0, min(h - height, (ys.start + ys.stop - height) // 2))
    x = max(0, min(w - width, (xs.start + xs.stop - width) // 2))
    window = np.s_[y:y+height, x:x+width]
    pair = Image.new('RGB', (616, 224), '#101827')
    draw = ImageDraw.Draw(pair)
    for i, (rgb, available, title) in enumerate(zip((*images, images[-1]), (*clear, clear[-1]),
                                                   ('Apr 2019', 'May 2026', 'May 2026 + candidate support'))):
        tile = rgb[:, window[0], window[1]].transpose(1, 2, 0).copy()
        tile[~available[window]] = (24, 29, 46)
        if i == 2:
            hit = support[window]
            tile[hit] = (.55 * tile[hit] + .45 * np.array([255, 30, 104])).astype(np.uint8)
        offset = i * 206
        pair.paste(Image.fromarray(tile).resize((204, 204), Image.Resampling.NEAREST), (offset, 20))
        draw.text((offset + 4, 3), title, fill='#e5eeff')
    pair.save(path, optimize=True)


def evidence(output, groups, zones, images, clear):
    sample, size = sample_clusters(groups, zones)
    windows = find_objects(groups)
    directory = output / 'audit_chips'
    directory.mkdir(exist_ok=True)
    rows = []
    for ident in sample:
        slices = windows[ident - 1]
        mask = groups == ident
        name = f'cluster-{ident:04d}'
        path = directory / f'{name}.png'
        chip(path, slices, mask, images, clear)
        rows.append(dict(cluster_id=name, chip=path.relative_to(output).as_posix(),
                         group_cells=int(mask[slices].sum()),
                         **{f'{kind}_cells': int((mask[slices] & zone[slices]).sum()) for kind, zone in zones.items()}))
    return rows, size


def montage(output, rows):
    cols, width, height = 2, 630, 254
    page = Image.new('RGB', (cols * width, height * math.ceil(len(rows) / cols)), '#101827')
    draw = ImageDraw.Draw(page)
    for i, row in enumerate(rows):
        x, y = i % cols * width, i // cols * height
        text = row['cluster_id'] + (f"  |  {row['label'].replace('_', ' ')}" if 'label' in row else '')
        draw.text((x + 6, y + 5), text, fill='#e5eeff')
        with Image.open(output / row['chip']) as panel:
            page.paste(panel, (x + 6, y + 24))
    page.save(output / 'audit_montage.png', optimize=True)


def publish(output, rows, frame_size):
    with LABELS_FILE.open(newline='') as f:
        labels = {row['cluster_id']: row for row in csv.DictReader(f)}
    if set(labels) != {r['cluster_id'] for r in rows}:
        raise ValueError('Visual labels do not match the seeded sample; review the generated audit chips')
    for row in rows:
        label = labels[row['cluster_id']]
        if label['label'] not in LABELS:
            raise ValueError(f"Invalid audit label: {label['label']}")
        row.update(label)
    if rows:
        with (output / 'audit.csv').open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
        montage(output, rows)
    counts = {label: sum(r['label'] == label for r in rows) for label in LABELS}
    positives = counts['new_buildings']
    return dict(seed=SEED, sample_target=SAMPLE_SIZE, clusters_in_frame=frame_size, clusters_audited=len(rows),
                labels=counts, positive_share=positives / len(rows), wilson_95=list(wilson(positives, len(rows))),
                reviewer="Team's AI agent, visually comparing the two Sentinel-2 dates; not field truth")
