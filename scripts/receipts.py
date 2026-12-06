import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

log = Path('log/calls.jsonl')
responses = Path('log/responses')
numbers = Path('twin/public/data/baseline/numbers.json')
manifest = Path('data/raw/manifest.json')


def utc():
    return datetime.now(timezone.utc).isoformat()


def write(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + '\n')


def rows():
    return [json.loads(line) for line in log.read_text().splitlines()]


def contains(node, value):
    if isinstance(node, dict):
        return any(contains(item, value) for item in node.values())
    if isinstance(node, list):
        return any(contains(item, value) for item in node)
    if type(node) in (float, int) and type(value) in (float, int):
        return math.isclose(node, value, rel_tol=0, abs_tol=1e-9)
    return type(node) is type(value) and node == value


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify(entry, ids):
    receipt = entry['call_id']
    if receipt not in ids:
        raise ValueError(f'Unknown receipt {receipt}')
    if not contains(json.loads((responses / (receipt + '.json')).read_text()), entry['value']):
        raise ValueError(f'Value missing from receipt {receipt}')
