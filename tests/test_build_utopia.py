import hashlib
import subprocess

from shapely.geometry import box, shape

from backend.files import BASE, FIXTURES, ROOT, load
from backend.geoio import collection, feature, metric, save
from backend.utopia_build import build_variant


def test_buildings_and_markers_rebuild_identically(tmp_path):
    features = load(FIXTURES / "utopia/interventions.geojson")["features"]
    house = features[1]
    house["properties"].update(height_m=12, built_m2=5000, zone_shares={"wildfire": .2})
    clear_geometry = shape(features[0]["geometry"]).representative_point()
    x, y = clear_geometry.coords[0]
    baseline = tmp_path / "baseline"
    save(baseline / "buildings.geojson", collection([
        feature("clear", box(x-.00001, y-.00001, x+.00001, y+.00001), {"h": 5}),
        feature("outside", box(x-.00301, y-.00001, x-.00299, y+.00001), {"h": 8}),
    ]))
    # A design-only measure on the garden tests deterministic marker separation.
    features.append(dict(features[2], id="access", properties=dict(
        features[2]["properties"], intervention_id="access", scored=False, effect_class="none")))
    first, second = tmp_path / "first", tmp_path / "second"
    stats = build_variant(first, features, baseline_dir=baseline)
    build_variant(second, list(reversed(features)), baseline_dir=baseline)
    for path in first.iterdir():
        assert hashlib.sha256(path.read_bytes()).digest() == hashlib.sha256(
            (second / path.name).read_bytes()).digest()
    buildings = load(first / "buildings.geojson")["features"]
    new = [f for f in buildings if f["properties"]["src"] == "design_input"]
    assert len(buildings) == stats["baseline"] - stats["cleared"] + len(new)
    assert stats["cleared"] == 1
    assert all(f["properties"]["h"] == 12 and f["properties"]["ground_m"] is not None for f in new)
    footprint = sum(metric(shape(f["geometry"])).area for f in new)
    assert abs(footprint - house["properties"]["built_m2"]) <= .01 * house["properties"]["built_m2"]
    markers = load(first / "markers.geojson")["features"]
    assert sorted(f["id"] for f in markers) == sorted(f["id"] for f in features)
    assert len({tuple(f["geometry"]["coordinates"]) for f in markers}) == len(features)
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", str(BASE)], cwd=ROOT, check=True)
