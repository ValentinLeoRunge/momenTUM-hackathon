"""Sample archived baseline receipts or independently audit a saved utopia."""
import argparse
import asyncio
import json
import math
from pathlib import Path
import random
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.receipts import rows, numbers
from backend.files import BASE, ROOT, load, lookup
from backend.pangeai import PangeAI, fingerprint
from backend.store import Store, valid_slug


def pick(n, seed):
    """Keep the baseline receipt selector used in phase one."""
    rng = random.Random(seed)
    vals = load(numbers)
    log = {r["call_id"]: r for r in rows() if r["call_id"] and not r["rerun"]}
    by_id = defaultdict(list)
    for key, record in vals.items():
        by_id[record["call_id"]].append(key)
    selected = []
    for rid in rng.sample(sorted(by_id), n):
        key = rng.choice(sorted(by_id[rid]))
        selected.append(dict(key=key, old=rid, tool=log[rid]["tool"], args=log[rid]["args"],
                             expected=vals[key]["value"], source=vals[key]["source"]))
    return selected


@dataclass(frozen=True)
class Sample:
    group: str
    key: str
    call_id: str
    path: str
    expected: object


def select_samples(ledger, direct, n, seed):
    """Draw distinct receipts within each group and disjoint groups when possible."""
    pools = {"Ledger": defaultdict(list), "Numbers": defaultdict(list)}
    for key, entry in sorted(ledger.items()):
        if key.startswith("delta."):
            continue
        seen = set()
        for term in entry["terms"]:
            for f in term["factors"]:
                if f["kind"] != "pangeai":
                    continue
                rid, path = f["call_id"], f["source_path"]
                if (rid, path) in seen:
                    continue
                seen.add((rid, path))
                pools["Ledger"][rid].append(Sample("Ledger", key, rid, path, f["value"]))
    for key, entry in sorted(direct.items()):
        rid, path = entry["call_id"], entry["source"].split(": ", 1)[-1]
        pools["Numbers"][rid].append(Sample("Numbers", key, rid, path, entry["value"]))

    rng = random.Random(seed)
    ledger_ids, number_ids = (set(ids) for ids in pools.values())
    shared = sorted(ledger_ids & number_ids)
    rng.shuffle(shared)
    selected = []
    for label, exclusive in (("Ledger", ledger_ids - number_ids), ("Numbers", number_ids - ledger_ids)):
        chosen = rng.sample(sorted(exclusive), min(n, len(exclusive)))
        # Earlier selections can reuse a receipt only after disjoint choices run out.
        taken = {s.call_id for s in selected}
        choices = [rid for rid in shared if rid not in taken] + [rid for rid in shared if rid in taken]
        chosen.extend(choices[: n - len(chosen)])
        for rid in chosen:
            selected.append(rng.choice(pools[label][rid]))
    return selected


def exact(actual, expected):
    if isinstance(actual, bool) != isinstance(expected, bool):
        return False
    return actual == expected


def rows_by_id(log):
    archived = {}
    for row in map(json.loads, log.read_text().splitlines()):
        if row.get("call_id") and not row.get("pending"):
            archived.setdefault(row["call_id"], row)
    return archived


async def replay_receipts(client, samples, log):
    """Each receipt refers to one page, including its logged offset."""
    requests = {}
    keys = {}
    for sample in samples:
        row = log[sample.call_id]
        key = (row["tool"], fingerprint(row["args"]))
        keys[sample.call_id] = key
        requests[key] = row

    async def one(row):
        try:
            # The public call follows next_offset. Audit just the recorded page.
            return await client._page(row["tool"], row["args"], rerun=True)
        except (RuntimeError, TimeoutError, ValueError) as exc:
            return exc

    results = await asyncio.gather(*(one(row) for row in requests.values()))
    by_args = dict(zip(requests, results))
    return {rid: by_args[key] for rid, key in keys.items()}


async def readback(client, ref, boundary, features, ledger):
    """Verify the full final chain, including housing from earlier rounds."""
    pages = await client.call("read_sites", {
        "sites_ref": ref, "boundary_ref": boundary, "layers": ["population"]
    }, rerun=True)
    ids = [page["call_id"] for page in pages]
    sites = [site for p in pages for site in p["payload"]["sites"]]
    echo = {site["id"]: site.get("residents") for site in sites}
    expected = {f["id"]: f["properties"].get("residents") for f in features}
    houses = {f["id"]: f["properties"]["residents"] for f in features
              if f["properties"]["effect_class"] == "house"}
    entries = ledger["population.placed"]
    placements = {factor["source_path"].rsplit(".", 1)[0]: factor["value"]
                  for term in entries["terms"] for factor in term["factors"]
                  if factor["kind"] == "design_input"}
    matches = len(sites) == len(expected) and all(
        key in echo and exact(echo[key], value) for key, value in expected.items()
    )
    ledger_match = houses == placements and math.fsum(houses.values()) == entries["value"]
    return {
        "matches": matches and ledger_match,
        "ids": ids, "features": len(sites), "houses": len(houses),
        "expected": entries["value"],
        "echo": math.fsum(echo[k] for k in houses if type(echo.get(k)) in (int, float)),
    }


def escape(value):
    if value is None:
        return "—"
    return str(value).replace("|", r"\|").replace("\n", " ")


async def audit(client, store, slug, n, seed, report):
    folder = store.root / valid_slug(slug)
    store.validate_saved(folder, slug)
    ledger = load(folder / "ledger.json")
    features = load(folder / "interventions.geojson")["features"]
    meta = load(folder / "meta.json")
    samples = select_samples(ledger, load(folder / "numbers.json"), n, seed)
    log = rows_by_id(client.log)
    archived = {s.call_id: load(client.responses / log[s.call_id]["response"]) for s in samples}
    boundary = load(BASE / "numbers.json")["city.boundary_ref"]["value"]

    replay, observed = await asyncio.gather(
        replay_receipts(client, samples, log),
        readback(client, meta["head_state_ref"], boundary, features, ledger),
        return_exceptions=True,
    )
    lines = [
        f"# Utopia receipt re-runs · {slug}", "",
        f"Sample seed {seed}. {len(samples)} recorded values from {len(archived)} distinct original receipts.", "",
        "| Source | Key and source path | Expected | Reproduced | Original receipt | Re-run receipt | Original data version | Re-run data version | Match |",
        "|---|---|---:|---:|---|---|---|---|---|",
    ]
    matches = 0
    version_changed = False
    for sample in samples:
        old = archived[sample.call_id]
        new = replay if isinstance(replay, BaseException) else replay[sample.call_id]
        before = old.get("data_version")
        after = None
        rid = got = None
        same = False
        if not isinstance(new, BaseException):
            rid, after = new.get("call_id"), new.get("data_version")
            version_changed |= before != after
            try:
                got = lookup(new, sample.path)
                same = bool(rid) and exact(got, sample.expected) and before == after
            except (KeyError, TypeError, ValueError, IndexError):
                pass
        key = f"`{sample.key}` · `{sample.path}`"
        items = (sample.group, key, sample.expected, got, sample.call_id,
                 rid, before, after, "✓" if same else "✗")
        lines.append("| " + " | ".join(map(escape, items)) + " |")
        matches += same
    lines.extend(["", f"{matches}/{len(samples)} sampled values matched exactly."])
    if len(archived) != 2 * n:
        lines.append(f"The saved sources supply {len(archived)} of the requested {2*n} distinct receipts.")
    if version_changed:
        lines.append("A data version changed. Rebuild the demo from the new receipts and repeat the audit.")

    lines.extend(["", "## Final PangeAI state", "", f"State ref `{meta['head_state_ref']}`."])
    echo_ok = not isinstance(observed, BaseException) and observed["matches"]
    if isinstance(observed, BaseException):
        lines.append(f"✗ Readback raised {type(observed).__name__}.")
    else:
        lines.extend([
            f"Receipts {', '.join(observed['ids'])}.",
            f"{'✓' if echo_ok else '✗'} {observed['features']} features and {observed['houses']} housing blocks.",
            f"Housing residents in ledger {observed['expected']}. Echoed residents {observed['echo']}.",
        ])
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Receipt audit matched {matches}/{len(samples)} values from {len(archived)} distinct calls. Report {report}")
    return matches == 2 * n and len(archived) == 2 * n and echo_ok


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--utopia")
    parser.add_argument("--n", type=int, default=5)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--mode", choices=("live", "relay", "fixture"))
    parser.add_argument("--report", type=Path, default=ROOT / "docs/qa/rerun_utopia.md")
    args = parser.parse_args()
    if args.n < 1:
        parser.error("--n must be positive")
    if not args.utopia:
        if args.seed is None:
            parser.error("--seed is required for baseline selection")
        print(json.dumps(pick(args.n, args.seed), ensure_ascii=False))
        return 0
    seed = args.seed if args.seed is not None else 20261205
    try:
        matched = asyncio.run(audit(PangeAI(args.mode, channel="c7-rerun"), Store(),
                                    args.utopia, args.n, seed, args.report))
    except (OSError, KeyError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    validation = subprocess.run([sys.executable, "scripts/check_ledger.py", "--all"], cwd=ROOT)
    return 0 if matched and validation.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
