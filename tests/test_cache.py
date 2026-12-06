import asyncio
import hashlib
import json
from functools import lru_cache
from jsonschema import validate
from shapely.geometry import shape
from scripts.blocks import build_blocks
from scripts.issues import catalog
from scripts.cache_qa import comparisons
from backend.cache import HAZARDS, collect
from backend.geoio import ROOT, DATA, BASE, read
from backend.files import lookup
from backend.pangeai import PangeAI

def digest(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def test_block_build_is_reproducible():
    actual=read(DATA/"blocks.geojson"); expected=digest(actual)
    for _ in range(2):assert digest(build_blocks())==expected
    assert len(actual["features"])<=200 and all(shape(f["geometry"]).is_valid for f in actual["features"])

def test_replay_and_integrity():
    async def offline(*args):raise AssertionError("Missing recorded toolkit receipt")
    data=asyncio.run(collect(PangeAI(mode="relay",transport=offline)))
    @lru_cache(None)
    def receipt(rid):return read(ROOT/"log/responses"/(rid+".json"))
    assert set(data["blocks"])=={f["id"] for f in read(DATA/"blocks.geojson")["features"]}
    for bid,b in data["blocks"].items():
        for v in b["metrics"].values():
            doc=receipt(v["call_id"]);path=v["source_path"]
            assert lookup(doc,".".join(path.split(".")[:3]))["id"]==bid
            assert lookup(doc,path)==v["value"]
    assert all(abs(d)<=.02 for _,_,_,d in comparisons(data))

def test_catalog():
    value=read(DATA/"issues.json")
    validate(value,read(ROOT/"schemas/issues.schema.json"))
    assert value==catalog()
    assert set(HAZARDS)=={layer for item in value if item["goal"]=="safety" for layer in item["layers"]}
    assert {i["id"] for i in value if i["goal"]=="quality"}=={"green","solar","wind","heat_comfort","nature_access"}
