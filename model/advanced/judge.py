"""Build the offline judge map and the training/validation diagnostic figure."""
import base64
from io import BytesIO
import json
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
import numpy as np
from PIL import Image

from model import satellite as base
from model.advanced.network import CLASSES

PALETTE = {'flood_river': '#3ba8fa', 'flood_coast': '#00d6df', 'wildfire': '#ff7b36',
           'liquefaction': '#e083ff', 'landslide': '#ffd43b', 'quake_pga': '#d07cff', 'hot_days': '#fa5c7c'}
WIDTH = 1440
FIND_NAMES = {'building': 'Building cluster', 'populated_built_area': 'Populated built-up area',
              'vegetated_open_space_in_built_up_areas': 'Vegetated open space in built-up areas',
              'new_built_surface': 'New built surface candidate', 'land_clearing': 'Land clearing candidate'}


def uri(payload, kind):
    return f'data:image/{kind};base64,' + base64.b64encode(payload).decode('ascii')


def image_uri(array, size, img_format, resample):
    buf = BytesIO()
    Image.fromarray(array).resize(size, resample).save(buf, format=img_format, optimize=True, quality=87)
    return uri(buf.getvalue(), img_format.lower())


def paths(geometry, inverse, scale):
    def segment(ring):
        coords = [inverse * p for p in ring.coords]
        return 'M' + 'L'.join(f'{x*scale:.2f},{y*scale:.2f}' for x, y in coords) + 'Z'

    polys = [geometry] if geometry.geom_type == 'Polygon' else geometry.geoms
    return ''.join(segment(r) for p in polys for r in [p.exterior, *p.interiors])


def diagnostics(path, m):
    fig = Figure(figsize=(10.2, 4.6), layout='constrained', facecolor='#f5f8ff')
    FigureCanvasAgg(fig)
    ax = fig.subplots(1, 2)
    for fold in m['fold_metrics']:
        ax[0].plot(range(1, len(fold['loss']) + 1), fold['loss'], label=f"Fold {fold['fold']}", linewidth=2)
    ax[0].set(title='Fine-tuning loss', xlabel='Epoch', ylabel='Masked BCE + soft Dice')
    ax[0].legend(loc='upper right', frameon=False)
    ax[0].grid(alpha=.2)
    scores = m['pooled_oof']
    values = np.array([a['calibration_operating_point']['confusion'] for a in scores.values()]).reshape(len(CLASSES), 4)
    rates = values / np.maximum(values[:, [0, 0, 2, 2]] + values[:, [1, 1, 3, 3]], 1)
    ax[1].imshow(rates, cmap='Blues', vmin=0, vmax=1, aspect='auto')
    for row in range(len(CLASSES)):
        for col in range(4):
            rate = rates[row, col]
            ax[1].text(col, row, f'{rate:.0%}\n{values[row,col]:,}', va='center', ha='center',
                       color='white' if rate > .58 else '#131c31', fontsize=8)
    ax[1].set_title('Out-of-fold confusion · calibrated operating points')
    ax[1].set_xticks(range(4), ['TN', 'FP', 'FN', 'TP'])
    ax[1].set_yticks(range(len(CLASSES)), [k.replace('_', ' ') for k in CLASSES])
    fig.savefig(path, dpi=150, facecolor=fig.get_facecolor())


def judge_markdown(output, features, headline):
    from model.advanced.headline import judge_section
    lines = ['# Satellite bonus: judge finds', '',
             'Sample only the [submitted GeoJSON](results/finds.geojson). The [offline atlas](results/judge.html) '
             'shows the same finds. Download the HTML and open it in a browser for the interactive layers.', '',
             'Each chip shows April 2019, May 2026, then May 2026 with the primary hazard in orange and the '
             'model support outlined. Building and change clusters may be disconnected where intervening cells '
             'fail the quality gates. The four held-out folds are mosaicked before polygonizing, but unscored '
             'validation margins can still cut off real development. '
             'Populated outlines follow low-vegetation image support and do not touch the '
             'validation tile margins; they are not administrative neighbourhood boundaries.', '',
             'Every outlined pixel is held out from its scoring model and scores at least 0.9. Each find '
             'contains at least 30 eligible pixels. Scores are against weak labels or are uncalibrated change '
             'evidence; they do not certify park use, active construction or habitability.', '']
    lines.extend(judge_section(headline))
    if not features:
        lines.extend(['No finds met the submission gates.', ''])
    for f in features:
        p = f['properties']
        title = FIND_NAMES[p['class_name']]
        hazard = p['primary_hazard'].replace('_', ' ')
        lines.extend([f"## {f['id']} · {title}", '',
                      f"- **Location:** {p['latitude']:.5f}, {p['longitude']:.5f}",
                      f"- **Primary hazard:** {hazard} — {p['primary_scenario']}",
                      f"- **Held-out score:** {p['score_mean']:.3f}"
                      f" · **Support:** {p['native_pixels']:,} pixels",
                      '', f"![{title}: 2019, 2026, and 2026 with the fitted polygon and hazard]"
                      f"(results/{p['chip']})", ''])
    (output.parent / 'JUDGES.md').write_text('\n'.join(lines))


def render(output, points, projected, before, after, zones, affine, valid, headline):
    from model.advanced.publish import STYLES
    h, w = valid.shape
    ratio = WIDTH / w
    size = (WIDTH, round(h * ratio))
    images = {}
    for date, rgb in (('2019', before), ('2026', after)):
        rgb = rgb.transpose(1, 2, 0).copy()
        rgb[~valid] = (rgb[~valid] * .55).astype(np.uint8)
        images[date] = image_uri(rgb, size, 'WEBP', Image.Resampling.LANCZOS)
    overlays = []
    for kind, band in zones.items():
        m = valid & (band >= base.ZONE_THRESHOLD)
        if not m.any():
            continue
        rgba = np.empty((h, w, 4), dtype=np.uint8)
        rgba[:, :, :3] = tuple(bytes.fromhex(PALETTE[kind][1:]))
        rgba[:, :, 3] = np.where(m, 102, 0)
        overlays.append(dict(kind=kind, color=PALETTE[kind], image=image_uri(rgba, size, 'PNG', Image.Resampling.NEAREST)))
    features = []
    for feature, (ident, geom) in zip(points, projected, strict=True):
        assert ident == feature['id']
        p = feature['properties']
        center = geom.representative_point()
        x, y = (~affine) * (center.x, center.y)
        features.append(dict(id=ident, **p, x=x*ratio, y=y*ratio, path=paths(geom, ~affine, ratio),
                             image=uri((output / p['chip']).read_bytes(), 'png')))
    data = dict(size=size, dates=images, hazards=overlays, regions=features, styles=STYLES, names=FIND_NAMES)
    template = Path(__file__).with_name('judge_template.html').read_text()
    serialized = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False).replace('<', '\\u003c')
    (output / 'judge.html').write_text(template.replace('/* JUDGE_PAYLOAD */', serialized))
    judge_markdown(output, points, headline)
    diagnostics(output / 'diagnostics.png', base.read_json(output / 'metrics.json'))
