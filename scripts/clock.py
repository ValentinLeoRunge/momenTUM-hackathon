"""Track elapsed build time and union of time spent waiting on parallel calls."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

path = Path('log/clock.json')
now = datetime.now(timezone.utc)
state = json.loads(path.read_text()) if path.exists() else {'start': now.isoformat(), 'steps': {}}
elapsed = (now - datetime.fromisoformat(state['start'])).total_seconds() / 60
limits = [10, 30, 60, 90, 130, 160, 180]
action = sys.argv[1]
if action == 'done':
    step = int(sys.argv[2])
    state['steps'][str(step)] = now.isoformat()
    late = elapsed - limits[step-1]
    print(f'{elapsed:.1f} min', 'ON TRACK' if late <= 0 else f'BEHIND by {late:.1f} min')
if action in ('done', 'start'):
    path.write_text(json.dumps(state, indent=2) + '\n')
if action in ('done', 'check'):
    starts, intervals = {}, []
    log = Path('log/calls.jsonl')
    for line in log.read_text().splitlines() if log.exists() else []:
        row = json.loads(line)
        key = row['tool'], row['args_hash']
        end = datetime.fromisoformat(row['time'])
        start = starts.setdefault(key, datetime.fromisoformat(row.get('started_at', row['time'])))
        if row.get('call_id') and not row.get('pending'):
            starts.pop(key)
            intervals.append((start, end, key[0]))
    intervals.extend((start, now, key[0]) for key, start in starts.items())
    last, total = None, 0
    for start, end, name in sorted(intervals):
        minutes = (end-start).total_seconds()/60
        if minutes > 5:
            print(f'SLOW: {name} {minutes:.1f} min')
        total += max(0, (end-max(last or start, start)).total_seconds()/60)
        last = max(last or end, end)
    if total > 45:
        print(f'SLOW TOTAL {total:.1f} min')
