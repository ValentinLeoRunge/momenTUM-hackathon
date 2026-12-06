import asyncio,json
from pathlib import Path
from backend.analyst import Analyst,ideas,neutral_answer
from backend.pangeai import PangeAI

def test_clarification_and_approval(tmp_path):
    first=json.loads(Path("tests/fixtures/pangeai/analyst-probe.json").read_text())
    calls=[]
    async def transport(tool,args):
        calls.append(tool)
        if tool=="answer_prompts":return {"status":"running"}
        if len(calls)==1:return first
        return {"analysis":{"analysis_id":"test","status":"waiting_for_input"},"state":{"open_prompts":[{"kind":"area","prompt_id":"area"}]},"digest":None}
    async def run():
        c=PangeAI("live",root=tmp_path,transport=transport)
        d=await Analyst(c).poll("test",timeout=3)
        assert d["status"]=="needs_user_approval"
        assert calls==["get_analysis","answer_prompts","get_analysis"]
        assert (tmp_path/"log/analyst/test.json").is_file()
    asyncio.run(run())

def test_screening_is_distinct():
    d={"analysis_id":"analyst-test","digest":{"analysis":"Improve path access at Cerro Alto using a second evacuation route.","resultSummary":{"tables":[{"columns":["place","screening"],"rows":[["Cerro Alto",42]]}]}}}
    findings=ideas(d)
    assert findings==ideas(d)
    assert all(f["source"]=="analyst" for f in findings)
    assert findings[0]["metrics"]["screening"]==dict(value=42,unit="analyst screening",source_path="digest.resultSummary.tables.0.rows.0.1",analysis_id="analyst-test")
    assert "Cerro Alto" in findings[1]["place_names"]
    assert neutral_answer({"kind":"anchor","prompt_id":"example"}) is None
