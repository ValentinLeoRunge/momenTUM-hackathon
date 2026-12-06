"""Bound the analyst wait and associate every late result with its originating round."""
import asyncio
from copy import deepcopy
import re
from uuid import uuid4

from .analyst import Analyst, APPROVAL_MESSAGE
from .config import settings
from .files import load, write

_TERMINAL = {"completed", "complete", "succeeded", "success", "finished", "done",
             "failed", "cancelled", "canceled", "error", "needs_user_approval", "needs_user_input"}
_SUCCESS = {"completed", "complete", "succeeded", "success", "finished", "done"}
_BACKGROUND = set()


def _retain(task):
    _BACKGROUND.add(task)
    task.add_done_callback(_BACKGROUND.discard)
    return task


def _active(state):
    return state["rounds"][:state["head"]]


def _load(path, default):
    return load(path) if path.is_file() else default


def _append(findings, extra):
    known = {f["id"] for f in findings}
    for finding in extra:
        if finding["id"] not in known:
            findings.append(finding)
            known.add(finding["id"])


def planner_ideas(findings):
    """Keep location identifiers and qualitative screening, never analyst metric values."""
    result = deepcopy(findings)
    quantity = re.compile(r"\d|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|"
                          r"eleven|twelve|dozen|hundred|thousand|million|percent|half|quarter)\b", re.I)
    for card in result:
        if card["source"] != "analyst":
            continue
        card["metrics"] = {}
        sentences = re.split(r"(?<=[.!?])\s+|\n", card["text"] or "")
        card["text"] = " ".join(s for s in sentences if not quantity.search(s))
    return result


def _history(client, state):
    root = client.root / "log/analyst"
    brief = _load(client.root / "twin/public/data/utopias/_cache/analyst_brief.json", {})
    findings = list(brief.get("findings", []))
    last_id = brief.get("analysis_id")
    for record in _active(state):
        for ident in record.get("analysis_ids", []):
            if not re.fullmatch(r"[\w-]+", ident):
                continue
            if ident.startswith("round-request-"):
                ident = _load(root / "requests" / (ident + ".json"), {}).get("analysis_id")
                if not ident:
                    continue
            result = _load(root / (ident + ".json"), {})
            if result.get("status") in _SUCCESS:
                from .analyst import ideas
                _append(findings, ideas(result))
            last_id = ident
    prior = _load(root / (last_id + ".json"), {}) if last_id else {}
    return findings, (settings.analyst_chat_id or (prior.get("analysis") or {}).get("chat_id"))


async def _publish(store, ticket, number, prior_ref, request, result):
    """Only amend the matching accepted round while holding its normal write lock."""
    if store is None:
        return
    while True:
        try:
            with store.lease():
                state = store.state()
                active = _active(state)
                if len(active) < number:
                    return
                entry = active[number - 1]
                parent = active[number - 2]["state_ref"] if number > 1 else None
                ids = entry.get("analysis_ids", [])
                aid = result["analysis_id"]
                if parent != prior_ref or entry["request"] != request or ticket not in ids:
                    return
                path = store.draft / "rounds" / str(number)
                feedback = load(path / "feedback.json")
                _append(feedback["findings"], result["findings"])
                feedback["analyst_status"] = result["status"]
                write(path / "feedback.json", feedback)
                # The original planner reasoning remains an accurate record of its inputs.
                write(path / "analyst.json", result)
                if ticket in ids:
                    resolved = [aid if i == ticket else i for i in ids]
                    entry["analysis_ids"] = list(dict.fromkeys(i for i in resolved if i))
                    write(store.draft / "state.json", state)
                return
        except RuntimeError as exc:
            if str(exc) != "A city update is in progress":
                raise
            await asyncio.sleep(.25)


def _message(stage, text):
    # Job messages have an independent channel so a late completion cannot reset "done".
    sink = getattr(stage, "analyst_message", None)
    if sink:
        sink(text)


async def with_analyst(toolkit_feedback, *, client, request, state, headlines, stage, enabled,
                       store=None, wait_s=None):
    """Run both reads concurrently. Always return a schema-valid feedback and list of IDs.

    For a slow start a local request id temporarily links the accepted round to the
    pending analysis. The worker replaces it with PangeAI's id when publishing.
    """
    if not enabled:
        return await toolkit_feedback(), []
    old, chat = _history(client, state)
    active = _active(state)
    parent = active[-1]["state_ref"] if active else None
    number = len(active) + 1
    ticket = "round-request-" + uuid4().hex
    ticket_path = client.root / "log/analyst/requests" / (ticket + ".json")
    wait_s = settings.analyst_wait_s if wait_s is None else wait_s
    analyst = Analyst(client)
    request_text = (f"Valparaíso. The current PangeAI state ref is {parent or 'baseline'}. "
                    f"Earlier changes: {'; '.join(headlines) or 'none'}. "
                    f"Goal: {request['goal']}. Issue: {request.get('issue') or 'free text'}. "
                    f"Resident request: {request.get('text') or ''}. "
                    f"Constraints: {request.get('constraints', {})}. Suggest concrete measures, named "
                    "places and hexes for this city state. Label any screening estimates.")
    result = {"analysis_id": None, "status": "starting", "findings": []}

    async def work():
        try:
            aid = await analyst.ask(request_text, chat_id=chat)
            result.update(analysis_id=aid, status="running")
            write(ticket_path, result)
            while True:
                record = await analyst.poll(aid, timeout=120)
                if record["status"] in _TERMINAL:
                    break
            result.update(status=record["status"],
                          findings=analyst.ideas(record) if record["status"] in _SUCCESS else [])
        except Exception as exc:
            # The toolkit and planner can still finish after an optional analyst failure.
            result.update(status="failed", error=type(exc).__name__)
        write(ticket_path, result)
        if result["status"] == "needs_user_approval":
            _message(stage, APPROVAL_MESSAGE)
        elif result["findings"]:
            for f in result["findings"]:
                _message(stage, "PangeAI analyst screening · " + (f.get("text") or "Idea available"))
        else:
            _message(stage, "PangeAI analyst · " + result["status"])

    deadline = asyncio.get_running_loop().time() + max(0, wait_s)
    work_task = _retain(asyncio.create_task(work()))
    # Queue the analyst request before running a feedback read that may finish locally.
    feedback = await asyncio.create_task(toolkit_feedback())
    await asyncio.wait({work_task}, timeout=max(0, deadline - asyncio.get_running_loop().time()))
    _append(feedback["findings"], old)
    if work_task.done():
        work_task.result()
        _append(feedback["findings"], result["findings"])
        feedback["analyst_status"] = result["status"]
        return feedback, [result["analysis_id"]] if result["analysis_id"] else []
    else:
        _message(stage, "PangeAI analyst is still working.")
        feedback["analyst_status"] = "running"

        async def late():
            await work_task
            await _publish(store, ticket, number, parent, request, result)

        _retain(asyncio.create_task(late()))
    return feedback, [ticket]
