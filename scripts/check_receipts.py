import json
from pathlib import Path
from receipts import digest, manifest, numbers, rows, verify, responses

ids=set()
errors=[]
for row in rows():
    ids.add(row['call_id'])
    if not (responses / row['response']).is_file():
        errors.append(row['response'])
for key,entry in json.loads(numbers.read_text()).items():
    try:
        verify(entry,ids)
    except (OSError, ValueError, KeyError) as exc:
        errors.append(f'{key}: {exc}')
for item in json.loads(manifest.read_text()):
    path=Path(item['path'])
    if not path.exists() or digest(path)!=item['sha256']:
        errors.append(str(path))
if errors:
    raise SystemExit('\n'.join(errors))
# Verify variant number paths and every ledger factor through the same validator as save.
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.store import Store
store=Store()
for meta in store.index():store.validate_saved(store.root/meta['slug'],meta['slug'])
print('Receipt and manifest checks passed')
