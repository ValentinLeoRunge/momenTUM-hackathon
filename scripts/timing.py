"""Time a build phase across invocations. Record completed intervals as JSONL."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("action", choices=["start", "end"])
parser.add_argument("phase", choices=[f"C{i}" for i in range(1, 8)])
args = parser.parse_args()
marker = Path(f"log/.started-{args.phase}")
now = datetime.now(timezone.utc).isoformat()
if args.action == "start":
    if not marker.exists():
        marker.write_text(now)
else:
    with Path("log/timing.jsonl").open("a") as log:
        print(json.dumps({"phase": args.phase, "start": marker.read_text(), "end": now}), file=log)
    marker.unlink()
