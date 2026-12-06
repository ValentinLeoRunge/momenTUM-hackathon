"""List unanswered requests for the Codex PangeAI connector."""
import argparse
import json
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--channel')
args=p.parse_args()
for path in sorted(Path('log/relay').glob('*.request.json')):
    if path.with_suffix('').with_suffix('.response.json').exists(): continue
    try: req=json.loads(path.read_text())
    except FileNotFoundError:continue
    if args.channel and args.channel!=req.get('channel'):continue
    print(json.dumps({'id':path.name.split('.')[0],**req},ensure_ascii=False))
