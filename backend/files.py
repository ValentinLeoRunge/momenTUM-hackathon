import json
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "twin/public/data/baseline"
UTOPIAS = BASE.parent / "utopias"
FIXTURES = ROOT / "tests/fixtures"
RESPONSES = ROOT / "log/responses"


def read(path):
    return Path(path).read_text(encoding="utf-8")


def load(path):
    return json.loads(read(path))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as tmp:
        json.dump(value, tmp, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2)
        tmp.write("\n")
    os.replace(tmp.name, path)


def lookup(doc, path):
    for part in path.split("."):
        doc = doc[int(part)] if isinstance(doc, list) else doc[part]
    return doc
