"""Append one PangeAI tool call to data/call_log.jsonl.
Usage: python scripts/calllog.py <tool> <call_id> '<json args>' '<what the result says / where it is used>'"""
import json, sys, datetime
tool, call_id, args, note = sys.argv[1:5]
with open("data/call_log.jsonl", "a") as f:
    f.write(json.dumps({"tool": tool, "call_id": call_id, "args": json.loads(args), "result": note,
                        "logged_at": datetime.datetime.now().isoformat(timespec="seconds")}, ensure_ascii=False) + "\n")
