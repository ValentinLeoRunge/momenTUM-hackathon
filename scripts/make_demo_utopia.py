"""Run a list of redesign requests through the regular round engine."""
import argparse
import asyncio
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import yaml
from jsonschema import validate, ValidationError

from backend.cache import load_cache
from backend.config import settings
from backend.files import ROOT, load, write
from backend.pangeai import PangeAI
from backend.rounds import HAZARDS, NUMBERS, SCHEMA, run_round
from backend.store import Store, valid_slug


def read_requests(path):
    records = yaml.safe_load(path.read_text())
    if not isinstance(records, list) or not records:
        raise ValueError("The requests file must contain an ordered list")
    ranked = sorted((h for h in HAZARDS if NUMBERS[f"hazard.{h}.counts"]["value"]),
                    key=lambda h: (-NUMBERS[f"hazard.{h}.residents_in_zone"]["value"], h))
    aliases = dict(zip(("$largest", "$second"), ranked))
    requests = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Each demo request must be an object")
        request = {"issue": None, "text": None, **record}
        issue = request["issue"]
        if isinstance(issue, str) and issue.startswith("$"):
            if issue not in aliases:
                raise ValueError(f"Unresolved hazard alias {issue}")
            request["issue"] = aliases[issue]
        request.setdefault("constraints", {"max_relocated_share": None, "keep_historic_core": False})
        validate(request, SCHEMA)
        requests.append(request)
    return requests


def audit(workspace, slug):
    subprocess.run([sys.executable, str(ROOT/"scripts/check_ledger.py"), "--utopia", slug,
                    "--workspace", str(workspace)], cwd=ROOT, check=True)
    subprocess.run([sys.executable, str(ROOT/"scripts/check_receipts.py")], cwd=ROOT, check=True)


def log_entries(path, start):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()[start:]]


def report(path, options, journal, calls, saved):
    title = "Valparaíso demo run" if options.mode == "live" else "Valparaíso fixture run"
    lines = [f"# {title}", "", f"Toolkit mode **{options.mode}**, planner **{options.planner}**, analyst **{options.analyst}**.",
             "", f"Saved state ref `{saved['head_state_ref']}`." if saved else "No named city was saved.", ""]
    for event in journal["events"]:
        request = event["request"]
        lines.extend([f"## Request {event['position'] + 1} · {event['status']}", "",
                      f"{request['goal'].capitalize()} · {request['issue'] or 'free text'}", "", request["text"] or "",
                      "", f"Duration {event['elapsed_s']:.2f} seconds.", ""])
        if event["stages"]:
            lines.extend(["Stages " + " → ".join(dict.fromkeys(event["stages"])) + ".", ""])
        if event["status"] == "failed":
            lines.extend([event["error"], ""])
            continue
        lines.extend([f"Round {event['round']} · state `{event['state_ref']}`.", "",
                      "Receipts " + ", ".join(f"`{rid}`" for rid in event["receipts"]) + ".", "",
                      "| Ledger delta | Raw value |", "|---|---:|"])
        for key, value in event["deltas"].items():
            lines.append(f"| `{key}` | {value} |")
        lines.append("")
        for lock in event["locks"]:
            lines.append(f"- **{lock['lock']}** · {lock['status']} · {lock['detail']}")
        lines.append("")
    slowest = sorted(calls, key=lambda r: -r.get("duration_s", 0))[:5]
    lines.extend(["## Slowest toolkit calls", "", "| Tool | Seconds | Receipt or analysis |", "|---|---:|---|"])
    for call in slowest:
        label = call.get("call_id") or call.get("analysis_id") or ("pending" if call.get("pending") else "refused")
        lines.append(f"| `{call['tool']}` | {call['duration_s']} | `{label}` |")
    lines.extend(["", f"Recorded request wall time {sum(e['elapsed_s'] for e in journal['events']):.2f} seconds.", ""])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines))


def accepted(store, position, request, stages, elapsed, record):
    reasoning = load(store.draft/"rounds"/str(record["round"])/"reasoning.json")
    receipts = [rid for key in ("draft_save_call_ids", "grade_call_ids", "save_call_ids", "echo_call_ids")
                for rid in record.get(key, [])]
    return {"position": position, "request": request, "status": "accepted", "stages": stages, "elapsed_s": elapsed,
            "round": record["round"], "state_ref": record["state_ref"], "receipts": receipts,
            "locks": reasoning["locks"], "deltas": {k: v["value"] for k, v in record["ledger"].items()
                                                    if k.startswith("delta.") and v["value"]}}


def record_feedback_numbers(store):
    """Keep a direct numeric example per receipt from the accepted feedback."""
    from scripts.set_number import write_variant_numbers

    path = store.draft/"numbers.json"
    values = load(path)
    seen = {v["call_id"] for v in values.values()}
    for number in range(1, store.state()["head"]+1):
        feedback = load(store.draft/"rounds"/str(number)/"feedback.json")
        for finding in feedback["findings"]:
            if finding["source"] != "toolkit":
                continue
            for key, measurement in finding["metrics"].items():
                receipt = measurement["call_id"]
                if receipt in seen:
                    continue
                seen.add(receipt)
                ident = f"site.r{number}-feedback.{finding['id']}.{key}"
                values[ident] = {"value": measurement["value"], "call_id": receipt,
                                 "source": "Toolkit feedback: "+measurement["source_path"],
                                 "unit": measurement["unit"]}
    write_variant_numbers(path, values)


async def build(options):
    requests = read_requests(options.requests)
    slug = valid_slug(options.slug)
    work = ROOT/"log/utopia-work"
    spec = {"requests": requests, "mode": options.mode, "planner": options.planner,
            "analyst": options.analyst, "name": options.name}
    if options.mode == "fixture":
        from scripts.demo_fixture import setup
        workspace = work/"fixtures"/slug
        client, store, overrides = setup(workspace, options.resume)
        report_path = workspace/"demo_run.md"
    else:
        workspace = ROOT
        client = PangeAI(mode=options.transport, channel="c7-demo")
        store = Store(draft=work/"demo-drafts"/slug/"_draft")
        overrides = lambda _request: {}
        report_path = ROOT/"docs/qa/demo_run.md"

    checkpoint = store.draft.parent/"run.json" if options.mode == "live" else workspace/"run.json"
    target = store.root/slug
    if options.resume:
        journal = load(checkpoint)
        prior = journal["spec"]
        if (prior != spec and
                {**spec, "requests": requests[:len(prior["requests"])]} != prior):
            raise ValueError("Resume requires the same requests, with optional additions at the end")
        journal["spec"] = spec
    else:
        if checkpoint.exists() or target.exists():
            raise ValueError(f"{slug} already has a run. Use --continue or choose another slug.")
        journal = {"spec": spec, "events": [], "start_log": len(log_entries(client.log, 0)), "pending": None}
    events = journal["events"]
    if journal["pending"]:
        pending = journal["pending"]
        current = store.state()
        if current["head"] > pending["head"]:
            record = current["rounds"][current["head"] - 1]
            if current["head"] != pending["head"] + 1 or record["request"] != requests[pending["position"]]:
                raise ValueError("Saved head does not match the interrupted request")
            events.append(accepted(store, pending["position"], record["request"], [], 0, record))
        journal["pending"] = None
    if options.resume and len(events) == len(requests) and not store.state()["head"]:
        events.clear()
    write(checkpoint, journal)
    saved = None
    try:
        for position in range(len(events), len(requests)):
            request = requests[position]
            stages = []
            print(f"Request {position+1} · {request['goal']} · {request['issue'] or 'free text'}", flush=True)

            def stage(name, message=None):
                stages.append(name)
                print(f"  {name}" + (f" · {message}" if message else ""), flush=True)

            start = monotonic()
            journal["pending"] = {"position": position, "head": store.state()["head"]}
            write(checkpoint, journal)
            try:
                record = await run_round(store, client, request, stage, planner_mode=options.planner,
                                         analyst=options.analyst=="on", **overrides(request))
            except (OSError, RuntimeError, ValueError, KeyError, TimeoutError, ValidationError) as exc:
                event = {"position": position, "request": request, "status": "failed", "error": str(exc),
                         "elapsed_s": monotonic()-start, "stages": stages}
                print(f"  Failed · {exc}", flush=True)
            else:
                event = accepted(store, position, request, stages, monotonic()-start, record)
                print(f"  Accepted · {record['state_ref']} · {event['deltas']}", flush=True)
                for lock in event["locks"]:
                    print(f"  {lock['lock']} · {lock['status']} · {lock['detail']}", flush=True)
            events.append(event)
            journal["pending"] = None
            write(checkpoint, journal)

        if store.state()["head"]:
            with store.lease():
                if options.mode=="live":
                    record_feedback_numbers(store)
                if target.exists():
                    old = load(target/"meta.json")
                    state = store.state()
                    if old["head_state_ref"] not in {r["state_ref"] for r in state["rounds"][:state["head"]]}:
                        raise ValueError("The named utopia does not belong to this checkpoint")
                version = "fixture" if options.mode=="fixture" else load_cache()["data_version"]
                model = "mock" if options.planner=="mock" else settings.llm_model
                saved = store.save(options.name, slug, model=model, version=version, replace_existing=options.resume)
            audit(workspace, slug)
            print(f"Saved to {target}", flush=True)
        return 0 if saved else 1
    finally:
        report(report_path, options, journal, log_entries(client.log, journal["start_log"]), saved)
        print(f"Run report · {report_path}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=Path, default=ROOT/"demo/requests.yaml")
    parser.add_argument("--name", default="Valparaíso 2100 — demo")
    parser.add_argument("--slug", default="demo")
    parser.add_argument("--mode", choices=("live", "fixture"), default="live")
    parser.add_argument("--planner", choices=("live", "mock"), default="live")
    parser.add_argument("--analyst", choices=("on", "off"), default="on")
    transport = settings.pangeai_mode if settings.pangeai_mode in ("live", "relay") else "relay"
    parser.add_argument("--transport", choices=("live", "relay"), default=transport)
    parser.add_argument("--continue", dest="resume", action="store_true")
    options = parser.parse_args()
    if options.mode == "fixture" and (options.planner != "mock" or options.analyst != "off"):
        parser.error("Fixture mode requires --planner mock --analyst off")
    if options.mode == "live" and options.planner != "live":
        parser.error("Use fixture toolkit mode for a mock planner")
    try:
        status = asyncio.run(build(options))
    except (OSError, ValueError, KeyError, RuntimeError, ValidationError, subprocess.CalledProcessError) as exc:
        parser.exit(1, str(exc)+"\n")
    raise SystemExit(status)


if __name__ == "__main__":
    main()
