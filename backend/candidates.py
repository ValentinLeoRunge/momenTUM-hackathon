"""Receipt-backed site suggestions. All thresholds are design rules in docs/qa/site_rules.md."""
from collections import deque
from functools import lru_cache
import hashlib
import math

import numpy as np
import rasterio
from rasterio.features import geometry_mask, rasterize, shapes
from shapely import prepare, union_all
from shapely.geometry import LineString, box, shape

from .cache import load_cache
from .geoio import BASE, DATA, LL_TO_M, boundary, design_area, inside_design_area, feature, lonlat, metric, read


NEIGHBORS = ((-1, 0), (0, -1), (0, 1), (1, 0))
ZONE_LIMIT = 0.2
SLOPE_LIMIT = 18
# New homes extend the existing city: empty land within this many 100 m cells of built-up cells.
URBAN_BUILT_M2 = 1000
URBAN_REACH_CELLS = 10
HOUSING_MAX_M2 = 120000
ANCHOR_HAZARDS = ("wildfire", "landslide", "flood_coast", "flood_river")
LIMITS = {"housing": 25, "green": 15, "energy": 15, "clear": 20, "anchor": 3}


@lru_cache(maxsize=1)
def source_data():
    bands = {}
    with rasterio.open(DATA / "mainland_screening_100m.tif") as screen:
        transform, grid_shape = screen.transform, screen.shape
        for index, key in enumerate(screen.descriptions, 1):
            bands[key] = screen.read(index, masked=True).astype(float).filled(np.nan)
    with rasterio.open(DATA / "mainland_land_100m.tif") as land:
        if land.transform != transform or land.shape != grid_shape:
            raise ValueError("Land and screening rasters must share a grid")
        for index, key in enumerate(land.descriptions, 1):
            bands[key] = land.read(index, masked=True).astype(float).filled(np.nan)
    return bands, transform


def footprint_ratio(cache=None):
    blocks = (load_cache() if cache is None else cache)["blocks"]
    # read_sites returns totals for these extensive layers in the field called mean.
    def total(layer):
        values = [block["metrics"][layer + ".mean"] for block in blocks.values()]
        if any(not v.get("call_id") or not v.get("source_path") for v in values):
            raise ValueError(f"Missing block reading provenance for {layer}")
        return math.fsum(v["value"] for v in values)

    built, residents = total("built_surface"), total("population")
    if built <= 0 or residents <= 0:
        raise ValueError("Positive citywide footprint and population are required")
    return built / residents


def _cell_areas(transform, grid_shape):
    rows, cols = np.indices((grid_shape[0] + 1, grid_shape[1] + 1))
    x, y = LL_TO_M.transform(*(transform @ (cols, rows)))
    # The cross product of the quadrilateral diagonals gives twice its area.
    return abs((x[1:, 1:] - x[:-1, :-1]) * (y[1:, :-1] - y[:-1, 1:])
               - (y[1:, 1:] - y[:-1, :-1]) * (x[1:, :-1] - x[:-1, 1:])) / 2


def _density(population, inside, areas):
    populated = inside & np.isfinite(population) & (population > 0)
    if not populated.any():
        raise ValueError("No populated cells inside the city screening grid")
    return float(np.quantile(population[populated] / areas[populated], 0.90))


def housing_density(bands, transform, city):
    """Residents per square metre at the 90th percentile of populated mainland cells."""
    population = bands["population"]
    inside = geometry_mask([city], population.shape, transform, invert=True)
    return _density(population, inside, _cell_areas(transform, population.shape))


def _cell(transform, row, col):
    west, north = transform @ (col, row)
    east, south = transform @ (col + 1, row + 1)
    return box(west, south, east, north)


def _clip_polygon(geom, city):
    clipped = geom.intersection(city)
    if not city.covers(clipped):
        # GEOS can round shared-edge intersection vertices just outside the source polygon.
        clipped = clipped.buffer(-1e-10)
    return clipped


def _site(kind, ident, geometry, score, **details):
    return feature(f"{kind}_{ident}", geometry, {
        "kind": kind, "centroid": list(geometry.centroid.coords[0]),
        "score": float(score), **details,
    })


def _rank(mask, scores):
    rows, cols = np.where(mask & np.isfinite(scores))
    order = np.lexsort((cols, rows, -scores[rows, cols]))
    return zip(rows[order].tolist(), cols[order].tolist())


def urban_distance(built, reach=URBAN_REACH_CELLS):
    """Cell steps to the nearest built-up cell, or infinity beyond *reach*."""
    urban = np.nan_to_num(built) >= URBAN_BUILT_M2
    distance = np.where(urban, 0., np.inf)
    front = urban.copy()
    for step in range(1, reach + 1):
        grown = front.copy()
        grown[1:] |= front[:-1]; grown[:-1] |= front[1:]
        grown[:, 1:] |= front[:, :-1]; grown[:, :-1] |= front[:, 1:]
        new = grown & ~np.isfinite(distance)
        distance[new] = step
        front = grown
    return distance


def _housing(bands, tx, city, available, inside, hazards, ratio):
    population = bands["population"]
    areas = _cell_areas(tx, population.shape)
    density = _density(population, inside, areas)
    compared = {"liquefaction" if h == "quake_pga" else h for h in hazards}
    zones = {}
    for hazard in sorted(compared | set(hazards)):
        key = hazard + ":in_zone" if hazard + ":in_zone" in bands else hazard
        zones[hazard] = bands[key]
    safe = available & (bands["slope"] < SLOPE_LIMIT) & (bands["built_surface"] < 1)
    for hazard in compared:
        safe &= zones[hazard] < ZONE_LIMIT
    for hazard in hazards:
        safe &= np.isfinite(zones[hazard])
    # Boundary cells require full coverage. The centre mask alone admits coastal slivers.
    fringe = geometry_mask([city.boundary], population.shape, tx, invert=True, all_touched=True)
    for r, c in zip(*np.where(fringe & safe)):
        safe[r, c] = city.covers(_cell(tx, r, c))
    distance = urban_distance(bands["built_surface"])
    safe &= np.isfinite(distance)
    sites = []
    # Closest to the existing city first, then flattest.
    for seed in _rank(safe, -(distance * 100 + bands["slope"])):
        if not safe[seed]:
            continue
        pending = deque([seed])
        seen = {seed}
        cells = []
        area = 0.
        while pending:
            r, c = pending.popleft()
            if area + areas[r, c] > HOUSING_MAX_M2:
                continue
            safe[r, c] = False
            cells.append((r, c))
            area += areas[r, c]
            for dr, dc in NEIGHBORS:
                n = r + dr, c + dc
                if 0 <= n[0] < safe.shape[0] and 0 <= n[1] < safe.shape[1] and n not in seen and safe[n]:
                    seen.add(n)
                    pending.append(n)
        if area < 10000:
            continue
        geom = union_all([_cell(tx, r, c) for r, c in cells])
        actual_area = metric(geom).area
        residents = math.fsum(population[cell] for cell in cells)
        capacity = actual_area * density - residents
        if capacity <= 0 or not 10000 <= actual_area <= HOUSING_MAX_M2 or not city.covers(geom):
            continue
        shares = {h: math.fsum(z[cell] * areas[cell] for cell in cells) / area
                  for h, z in zones.items()}
        risks = ["quake_pga"] if shares.get("quake_pga", 0) >= 0.5 else []
        ident = hashlib.sha256(str(sorted(cells)).encode()).hexdigest()[:16]
        sites.append(_site("housing", ident, geom, capacity, capacity=capacity, area_m2=actual_area,
                           existing_residents=residents, density_residents_ha=density * 10000,
                           cells=sorted(cells), zone_shares=shares, built_m2_per_resident=ratio,
                           urban_distance_m=float(distance[seed]) * 100,
                           accepted_risks_required=risks))
        if len(sites) == LIMITS["housing"]:
            break
    return sites


def _value(metrics, key):
    return metrics.get(key, {}).get("value")


def _block_sites(blocks, cache, occupied, city, issue, hazards):
    energy = "wind_speed_100m" if issue == "wind" else "solar_pvout"
    requested = "liquefaction" if issue in ("quake", "quake_pga", "earthquake") else issue
    clear_layers = [requested] if requested in hazards or requested in (*ANCHOR_HAZARDS, "liquefaction", "hot_days") else sorted(set(hazards) - {"quake_pga"})
    candidates = {"clear": [], "energy": []}
    for ident, g in blocks.items():
        m = cache["blocks"][ident]["metrics"]
        if occupied.intersects(g) and occupied.intersection(g).area > 0:
            continue
        # The block tiler simplifies borders slightly; final suggestions use the exact boundary.
        geom = _clip_polygon(g, city)
        if geom.is_empty or geom.geom_type not in ("Polygon", "MultiPolygon"):
            continue
        area = _value(m, "area_m2")
        exposures = [(v, h) for h in clear_layers if (v := _value(m, h + ".residents_in_zone")) is not None and v > 0]
        if exposures and area and area > 0:
            people, hazard = max(exposures)
            candidates["clear"].append(_site("clear", ident, geom, people * 10000 / area,
                                            block_id=ident, hazard=hazard, basis="residents_in_zone_per_ha",
                                            evidence=m[hazard + ".residents_in_zone"], area_evidence=m["area_m2"]))
        potential = _value(m, energy + ".mean")
        cover = [v["value"] for k, v in m.items() if k.startswith("land_cover.shares.") and k != "land_cover.shares.water"]
        footprint = _value(m, "built_surface.mean")
        water = _value(m, "land_cover.shares.water") or 0
        if potential is not None and footprint is not None and footprint < 1 and any(cover) and water == 0:
            # The toolkit checks the full municipal ref against the final polygon.
            # Keep the energy layout inside the screened block and away from its edges.
            interior = metric(geom).buffer(-35)
            if not interior.is_empty and interior.area >= 100:
                candidates["energy"].append(_site("energy", ident, lonlat(interior), potential, block_id=ident,
                                                  resource=energy, basis="block_mean", evidence=m[energy + ".mean"]))
    return [f for kind, sites in candidates.items()
            for f in sorted(sites, key=lambda s: (-s["properties"]["score"], s["id"]))[:LIMITS[kind]]]


def _green(bands, tx, city, available, blocks, cache, cleared, other_used):
    sites = []
    # Respect existing vegetation and open water even inside an accepted clearance.
    convertible = ((bands["land_cover:bare"] + bands["land_cover:built-up"] >= 1 - 1e-6)
                   & (bands["land_cover:water"] == 0))
    for f in sorted(cleared, key=lambda f: f["id"]):
        cleared_geom = _clip_polygon(shape(f["geometry"]), city).difference(other_used)
        if cleared_geom.is_empty:
            continue
        mask = convertible & geometry_mask([cleared_geom], available.shape, tx, invert=True, all_touched=True)
        cover = union_all([shape(g) for g, _ in shapes(mask.astype("uint8"), mask=mask, transform=tx)])
        geom = cleared_geom.intersection(cover)
        if geom.geom_type in ("Polygon", "MultiPolygon") and geom.area > 0:
            sites.append(_site("green", f["id"], geom, 0, basis="prior_clearance"))
        if len(sites) == LIMITS["green"]:
            return sites

    ids = sorted(blocks)
    labels = rasterize([(blocks[i], n) for n, i in enumerate(ids, 1)], out_shape=available.shape, transform=tx, dtype="int32")
    eligible = available & (bands["built_surface"] < 1) & convertible
    elevation = bands["elevation"]
    ravine = np.zeros_like(eligible)
    e = elevation[1:-1, 1:-1]
    ravine[1:-1, 1:-1] = ((e < elevation[:-2, 1:-1]) & (e < elevation[2:, 1:-1])
                            | (e < elevation[1:-1, :-2]) & (e < elevation[1:-1, 2:]))
    ranked = []
    for r, c in zip(*np.where(eligible & (labels > 0))):
        ident = ids[labels[r, c] - 1]
        m = cache["blocks"][ident]["metrics"]
        pop = _value(m, "population.mean")
        ndvi = _value(m, "greenness.mean")
        if not ravine[r, c] and not (pop and pop > 0 and ndvi is not None):
            continue
        basis = "ravine_cell" if ravine[r, c] else "low_greenness_populated_block"
        geom = _clip_polygon(_cell(tx, r, c).intersection(blocks[ident]), city)
        if geom.geom_type not in ("Polygon", "MultiPolygon") or geom.area == 0:
            continue
        ranked.append(_site("green", f"{r}_{c}", geom, -ndvi if ndvi is not None else -1,
                            block_id=ident, basis=basis, evidence=m.get("greenness.mean")))
    ranked.sort(key=lambda f: (f["properties"]["basis"] != "ravine_cell", -f["properties"]["score"], f["id"]))
    return (sites + ranked)[:LIMITS["green"]]


def _anchors(bands, tx, inside, city, occupied, issue):
    sites = []
    elevation, pop = bands["elevation"], bands["population"]
    nr, nc = inside.shape
    requested = [issue] if issue in ANCHOR_HAZARDS else ANCHOR_HAZARDS
    for hazard in requested:
        zone = bands["flood_coast" if hazard == "flood_coast" else hazard + ":in_zone"]
        mask = inside & (zone > 0) & (bands["land_cover:water"] < 0.5)
        if hazard == "landslide":
            mask &= (pop > 0) & (bands["slope"] >= SLOPE_LIMIT)
        chosen = []
        for r, c in _rank(mask, zone * (1 + np.nan_to_num(pop))):
            if any(abs(r - a) <= 1 and abs(c - b) <= 1 for a, b in chosen):
                continue
            # Select the actual shared edge or the segment between occupied channel cells.
            directions = [(dr, dc) for dr, dc in NEIGHBORS if 0 <= r + dr < nr and 0 <= c + dc < nc]
            if hazard == "landslide":
                directions.sort(key=lambda d: -elevation[r + d[0], c + d[1]])
            for dr, dc in directions:
                n = r + dr, c + dc
                if hazard == "wildfire" and not (zone[n] == 0 and elevation[n] > elevation[r, c]):
                    continue
                if hazard == "flood_coast" and not bands["land_cover:water"][n] >= 0.5:
                    continue
                if hazard == "flood_river":
                    if not zone[n] > 0:
                        continue
                    coords = [(c + 0.5, r + 0.5), (n[1] + 0.5, n[0] + 0.5)]
                elif dr:
                    y = r + int(dr > 0)
                    coords = [(c, y), (c + 1, y)]
                else:
                    x = c + int(dc > 0)
                    coords = [(x, r), (x, r + 1)]
                line = LineString([tx @ p for p in coords])
                if not city.covers(line) or occupied.intersects(line):
                    continue
                sites.append(_site("anchor", f"{hazard}_{r}_{c}", line, zone[r, c], hazard=hazard,
                                   anchor_wkt=line.wkt, row=r, col=c))
                chosen.append((r, c))
                break
            if len(chosen) == LIMITS["anchor"]:
                break
    return sites


def suggest(used_features=(), issue=None):
    bands, tx = source_data()
    cache = load_cache()
    blocks = {f["id"]: shape(f["geometry"]) for f in read(DATA / "blocks.geojson")["features"]}
    # Density is a citywide reference; placement is limited to the rendered design area.
    inside = geometry_mask([boundary()], bands["population"].shape, tx, invert=True)
    city = design_area()
    prepare(city)
    population = bands["population"]
    design = geometry_mask([city], population.shape, tx, invert=True)
    used = list(used_features)
    cleared = [f for f in used if f["properties"].get("effect_class") == "relocate_out"]
    occupied = union_all([shape(f["geometry"]) for f in used])
    other_used = union_all([shape(f["geometry"]) for f in used if f["properties"].get("effect_class") != "relocate_out"])
    available = design & np.isfinite(population) & (bands["land_cover:water"] == 0)
    if not occupied.is_empty:
        available &= geometry_mask([occupied], population.shape, tx, all_touched=True)
    numbers = read(BASE / "numbers.json")
    hazards = {k.split(".")[1] for k, v in numbers.items() if k.endswith(".counts") and v["value"]}
    sites = _housing(bands, tx, city, available, inside, hazards, footprint_ratio(cache))
    west, north = tx @ (0, 0)
    east, south = tx @ (population.shape[1], population.shape[0])
    extent = box(west, south, east, north)
    mainland_blocks = {ident: g for ident, g in blocks.items() if extent.covers(g) and inside_design_area(g, city)}
    sites += _block_sites(mainland_blocks, cache, occupied, city, issue, hazards)
    sites += _green(bands, tx, city, available, blocks, cache, cleared, other_used)
    sites += _anchors(bands, tx, design, city, occupied, issue)
    return sorted(sites, key=lambda f: (f["properties"]["kind"], -f["properties"]["score"], f["id"]))
