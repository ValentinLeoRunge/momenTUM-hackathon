import shutil

import pytest
from jsonschema import validate

from backend.files import FIXTURES, ROOT, load, write
from backend.store import Store


def test_save_load_save_and_delete(tmp_path):
    receipts = tmp_path / "log/responses"
    receipts.mkdir(parents=True)
    store = Store(tmp_path / "utopias", tmp_path / "work", receipts)
    shutil.copytree(FIXTURES / "utopia", store.draft)
    shutil.copy(FIXTURES / "pangeai/fixture-toolkit.json", receipts)
    log = receipts.parent / "calls.jsonl"
    log.write_text('{"call_id":"fixture-toolkit"}\n{"call_id":"fixture-save-1"}\n{"call_id":"fixture-save-2"}\n')
    with store.lease():
        first = store.save("Álamo")
        initial = store.load_named(first["slug"])
        assert initial["head"] == first["rounds"]
        second = store.save("Álamo")
        assert second["slug"] == "alamo-2"
        left, right = [store.root / meta["slug"] for meta in (first, second)]
        for path in left.rglob("*"):
            if path.is_file() and path.name != "meta.json":
                assert path.read_bytes() == (right / path.relative_to(left)).read_bytes()
        index = load(store.root / "index.json")
        validate(index, load(ROOT / "schemas/utopia_index.schema.json"))
        assert index == [first, second]
        path = store.draft / "ledger.json"
        ledger = load(path)
        ledger["green_area"]["value"] += 1
        write(path, ledger)
        with pytest.raises(ValueError, match="green_area"):
            store.save("Broken")
        assert load(store.root / "index.json") == index
        assert not (store.root / "broken").exists()
        store.delete(first["slug"])
        assert load(store.root / "index.json") == [second]
        assert not left.exists() and log.exists()
