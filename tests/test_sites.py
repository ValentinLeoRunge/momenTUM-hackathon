import hashlib
import json
from functools import lru_cache

import pytest
from shapely import from_wkt
from shapely.geometry import LineString, shape

from backend import candidates
from backend.cache import load_cache
from backend.geoio import ROOT, boundary, design_area, feature, metric


@lru_cache(maxsize=1)
def baseline_sites():
    return candidates.suggest()


def digest(sites):
    return hashlib.sha256(json.dumps(sites, sort_keys=True, allow_nan=False).encode()).hexdigest()


def test_suggestions_repeat_and_housing_cells_meet_every_screen():
    sites = baseline_sites()
    assert digest(sites) == digest(candidates.suggest())
    assert len({f["id"] for f in sites}) == len(sites)
    assert {f["properties"]["kind"] for f in sites} == {"housing", "energy", "green", "clear", "anchor"}
    city = design_area()
    official = boundary()
    bands, tx = candidates.source_data()
    density = candidates.housing_density(bands, tx, official)
    allocated = set()
    for site in sites:
        geom = shape(site["geometry"])
        assert geom.is_valid and city.covers(geom) and official.covers(geom)
        p = site["properties"]
        if p["kind"] != "housing":
            continue
        cells = set(map(tuple, p["cells"]))
        assert not cells & allocated
        allocated.update(cells)
        assert geom.geom_type == "Polygon" and 10000 <= metric(geom).area <= candidates.HOUSING_MAX_M2
        assert p["urban_distance_m"] <= candidates.URBAN_REACH_CELLS * 100
        connected = {min(cells)}
        while True:
            reached = connected | {(r + dr, c + dc) for r, c in connected for dr, dc in candidates.NEIGHBORS} & cells
            if reached == connected:
                break
            connected = reached
        assert connected == cells
        for cell in cells:
            assert bands["slope"][cell] < 18 and bands["land_cover:water"][cell] == 0
            assert bands["built_surface"][cell] < 1
            assert all(bands[h + ":in_zone"][cell] < .2 for h in ("liquefaction", "wildfire", "landslide"))
        assert p["accepted_risks_required"] == ["quake_pga"] and p["zone_shares"]["quake_pga"] >= .5
        residents = sum(bands["population"][cell] for cell in cells)
        assert p["capacity"] == pytest.approx(metric(geom).area * density - residents)
        assert p["built_m2_per_resident"] == pytest.approx(candidates.footprint_ratio())
    assert allocated


def test_footprint_ratio_reproduces_block_totals_from_original_receipts():
    cache = load_cache()
    pages = {}
    totals = {}
    for layer, unit in (("population", "people"), ("built_surface", "m2")):
        total = 0
        for block in cache["blocks"].values():
            reading = block["metrics"][layer + ".mean"]
            call_id = reading["call_id"]
            if call_id not in pages:
                pages[call_id] = json.loads((ROOT / "log" / "responses" / (call_id + ".json")).read_text())
            receipt = pages[call_id]
            assert receipt["payload"]["total_units"][layer] == unit
            value = receipt
            for part in reading["source_path"].split("."):
                value = value[int(part)] if isinstance(value, list) else value[part]
            assert value == reading["value"]
            total += value
        totals[layer] = total
    assert candidates.footprint_ratio(cache) == pytest.approx(totals["built_surface"] / totals["population"])


def test_ranked_block_suggestions_and_hazard_anchor_geometry():
    cache = load_cache()
    for issue in ("wind", "flood_coast"):
        sites = candidates.suggest(issue=issue)
        energy = [f["properties"] for f in sites if f["properties"]["kind"] == "energy"]
        resource = "wind_speed_100m" if issue == "wind" else "solar_pvout"
        assert energy and all(p["resource"] == resource and p["score"] ==
                              cache["blocks"][p["block_id"]]["metrics"][resource + ".mean"]["value"] for p in energy)
        assert [p["score"] for p in energy] == sorted((p["score"] for p in energy), reverse=True)
        clear = [f["properties"] for f in sites if f["properties"]["kind"] == "clear"]
        assert clear and all(p["score"] == pytest.approx(p["evidence"]["value"] * 10000 / p["area_evidence"]["value"]) for p in clear)
        anchors = [f for f in sites if f["properties"]["kind"] == "anchor"]
        assert {f["properties"]["hazard"] for f in anchors} == (set(candidates.ANCHOR_HAZARDS) if issue == "wind" else {"flood_coast"})
        if issue == "flood_coast":
            assert {p["hazard"] for p in clear} == {"flood_coast"}
        for f in anchors:
            line = shape(f["geometry"])
            assert isinstance(line, LineString) and line.length > 0
            assert from_wkt(f["properties"]["anchor_wkt"]).equals_exact(line, 1e-12)


def test_prior_land_drops_out_and_only_cleared_space_can_be_reused():
    sites = baseline_sites()
    picked = {kind: next(f for f in sites if f["properties"]["kind"] == kind) for kind in ("housing", "green")}
    house = shape(picked["housing"]["geometry"])
    garden = shape(picked["green"]["geometry"])
    used = [feature("built", house, {"effect_class": "house"}),
            feature("cleared", garden, {"effect_class": "relocate_out"})]
    round_two = candidates.suggest(used_features=used)
    assert all(shape(f["geometry"]).intersection(house).area < 1e-13 for f in round_two)
    reuse = [f for f in round_two if f["properties"].get("basis") == "prior_clearance"]
    assert reuse and all(garden.covers(shape(f["geometry"])) for f in reuse)
    used.append(feature("new_garden", garden, {"effect_class": "green"}))
    assert all(f["properties"].get("basis") != "prior_clearance" for f in candidates.suggest(used))
