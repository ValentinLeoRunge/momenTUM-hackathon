"""Receipt-backed exposure, relocation and quality accounting for accepted rounds."""
import copy
import math
import re

from .allocation import allocate
from .files import BASE, RESPONSES, load, lookup

POPULATION = "city.residents_2025"
EXPOSURE = ".residents_in_zone"
# The brief scores "fewer people and buildings in harm's way", hazard by hazard.
BUILT = ".built_m2_in_zone"


def factor(value, call_id, path, round_no=0):
    return dict(value=value, call_id=call_id, source_path=path, round=round_no,
                kind="pangeai" if call_id else "design_input")


def term(sign, *factors):
    return {"sign": sign, "factors": list(factors)}


def total(terms):
    return math.fsum(t["sign"] * math.prod(f["value"] for f in t["factors"]) for t in terms)


def metric(terms, unit):
    return dict(terms=terms, unit=unit, value=total(terms))


def hazard_formula(key):
    """Define dependencies by metric name, so a saved formula cannot swap hazards."""
    match = re.fullmatch(r"(delta\.)?(hazard\.[^.]+)\.(share|counts)", key)
    if not match:
        return None
    delta, hazard, kind = match.groups()
    exposure = hazard + EXPOSURE
    if kind == "share":
        return "resident_share", [(delta or "") + exposure, POPULATION]
    inputs = [exposure, POPULATION]
    if delta:
        inputs.append("delta." + exposure)
    return "threshold_change" if delta else "challenge_threshold", inputs


def derived_value(key, values):
    formula, _ = hazard_formula(key)
    exposed, population, *change = values
    if formula == "resident_share":
        if population <= 0:
            raise ValueError("resident share needs a positive population")
        return exposed / population
    # Challenge brief, population eligibility rule (BUILD.md §2).
    threshold = min(10000, .05 * population)
    eligible = lambda people: int(not key.endswith("hot_days.counts") and people >= threshold)
    return eligible(exposed) - eligible(exposed - change[0]) if change else eligible(exposed)


def add_hazard_metrics(snapshot, *, deltas):
    for exposure in list(snapshot):
        if exposure.startswith("delta.") or not exposure.endswith(EXPOSURE):
            continue
        hazard = exposure.removesuffix(EXPOSURE)
        for prefix in (("", "delta.") if deltas else ("",)):
            for suffix, unit in ((".share", "resident fraction"), (".counts", "indicator")):
                key = prefix + hazard + suffix
                operation, inputs = hazard_formula(key)
                snapshot[key] = dict(value=derived_value(key, [snapshot[i]["value"] for i in inputs]),
                                     unit=unit, terms=[], formula=operation, inputs=inputs)


def baseline(numbers=None):
    numbers = numbers if numbers is not None else load(BASE / "numbers.json")
    result = {}
    for key, entry in numbers.items():
        if key.endswith(EXPOSURE) or key.endswith(BUILT) or key == POPULATION:
            receipt = factor(entry["value"], entry["call_id"], entry["source"].split(": ", 1)[1])
            result[key] = metric([term(1, receipt)], entry["unit"])
    result["population.relocated"] = metric([], "people")
    result["population.placed"] = metric([], "people")
    result["green_area"] = metric([], "m²")
    add_hazard_metrics(result, deltas=False)
    return result


def grade_snapshot(previous, features, measurements, round_no):
    snapshot = copy.deepcopy({k: v for k, v in previous.items()
                              if not k.startswith("delta.") and not hazard_formula(k)})
    exposure_keys = [k for k in snapshot if k.endswith(EXPOSURE)]
    built_keys = [k for k in snapshot if k.endswith(BUILT)]
    # Older snapshots recorded each housing allocation once per hazard, before
    # population.placed became a separate cumulative metric.
    if "population.placed" not in snapshot:
        prior_terms = snapshot[exposure_keys[0]]["terms"] if exposure_keys else []
        placed = [term(1, t["factors"][0]) for t in prior_terms
                  if t["sign"] == 1 and t["factors"][0]["kind"] == "design_input"]
        snapshot["population.placed"] = metric(placed, "people")
    snapshot.setdefault("population.relocated", metric([], "people"))
    snapshot.setdefault("green_area", metric([], "m²"))
    starting_lengths = {k: len(m["terms"]) for k, m in snapshot.items()}
    for feature in features:
        ident = feature["id"]
        p = feature["properties"]
        kind = p["effect_class"]
        if kind == "none":
            continue
        m = measurements[ident]
        if kind in ("house", "relocate_out"):
            if kind == "house":
                residents = factor(p["residents"], None, ident + ".residents", round_no)
                snapshot["population.placed"]["terms"].append(term(1, residents))
            else:
                snapshot["population.relocated"]["terms"].append(term(1, m["population"]))
            for key in exposure_keys:
                exposure = m["hazards"][key.split(".")[1]]
                contribution = (term(1, residents, exposure["share"]) if kind == "house"
                                else term(-1, exposure["people"]))
                snapshot[key]["terms"].append(contribution)
            for key in built_keys:
                exposure = m["hazards"].get(key.split(".")[1]) or {}
                if kind == "house":
                    if not exposure.get("share"):
                        continue
                    built = factor(p["built_m2"], None, ident + ".built_m2", round_no)
                    snapshot[key]["terms"].append(term(1, built, exposure["share"]))
                elif exposure.get("built"):
                    snapshot[key]["terms"].append(term(-1, exposure["built"]))
        elif kind == "green":
            snapshot["green_area"]["terms"].append(term(1, m["area"]))
        elif kind == "energy_site":
            wind = "wind" in p["addresses"] or "wind" in p["type"].lower()
            layer = "wind_speed_100m" if wind else "solar_pvout"
            snapshot[f"energy.{ident}.{layer}"] = metric([term(1, m[layer])], "m/s" if wind else "kWh/kWp/day")
            snapshot[f"energy.{ident}.area"] = metric([term(1, m["area"])], "m²")
    for key, entry in list(snapshot.items()):
        entry["value"] = total(entry["terms"])
        added = entry["terms"][starting_lengths.get(key, 0):]
        snapshot["delta." + key] = metric(added, entry["unit"])
    add_hazard_metrics(snapshot, deltas=True)
    return snapshot


class LockFailure(ValueError):
    def __init__(self, locks):
        self.locks = list(locks)
        super().__init__(" | ".join(f"{r['lock']}: {r['detail']}" for r in locks if r["status"] == "fail"))


def verify_ledger(ledger, features, responses=RESPONSES, logged=None):
    """Recompute from saved toolkit values and allocated feature properties."""
    design = {f["id"]: f["properties"] for f in features}
    documents = {}
    verified = {}
    for key, entry in ledger.items():
        try:
            if hazard_formula(key):
                continue
            if "formula" in entry or "inputs" in entry:
                raise ValueError("unexpected derived metric")
            for t in entry["terms"]:
                if type(t["sign"]) is not int or t["sign"] not in (-1, 1) or not t["factors"]:
                    raise ValueError("invalid signed product")
                for f in t["factors"]:
                    if type(f["round"]) is not int or f["round"] < 0:
                        raise ValueError("invalid source round")
                    if f["kind"] == "pangeai":
                        rid = f["call_id"]
                        if (not isinstance(rid, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", rid)
                                or logged is not None and rid not in logged):
                            raise ValueError("unlogged receipt")
                        if rid not in documents:
                            documents[rid] = load(responses / (rid + ".json"))
                        doc = documents[rid]
                        if doc.get("call_id", rid) != rid:
                            raise ValueError("receipt ID mismatch")
                        actual = lookup(doc, f["source_path"])
                    elif f["kind"] == "design_input":
                        fid, prop = f["source_path"].rsplit(".", 1)
                        p = design[fid]
                        if (f["call_id"] is not None or prop not in ("residents", "built_m2") or p["effect_class"] != "house"
                                or p["round"] != f["round"]):
                            raise ValueError("invalid housing allocation source")
                        actual = p[prop]
                    else:
                        raise ValueError("unknown source kind")
                    if (type(actual) not in (int, float) or type(f["value"]) not in (int, float)
                            or not math.isfinite(actual) or actual != f["value"]):
                        raise ValueError(f"source mismatch at {f['source_path']}")
            verified[key] = total(entry["terms"])
            if type(entry["value"]) not in (int, float) or verified[key] != entry["value"]:
                raise ValueError("arithmetic mismatch")
        except (ValueError, KeyError, OSError, TypeError, IndexError) as exc:
            raise ValueError(f"{key}: {exc}") from exc
    for key, entry in ledger.items():
        spec = hazard_formula(key)
        if not spec:
            continue
        try:
            operation, inputs = spec
            if entry["formula"] != operation or entry["inputs"] != inputs or entry["terms"]:
                raise ValueError("wrong formula or operands")
            expected = derived_value(key, [verified[i] for i in inputs])
            if type(entry["value"]) not in (int, float) or entry["value"] != expected:
                raise ValueError("formula mismatch")
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"{key}: {exc}") from exc
