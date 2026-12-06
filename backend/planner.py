"""Structured proposal calls. Provider outputs become plans only after local grading."""
import asyncio
import time
import hashlib
import json
from datetime import datetime, timezone
import httpx
import jsonschema
from dotenv import dotenv_values
import os
from .files import ROOT,FIXTURES,load,read

SCHEMA=load(ROOT/"schemas/proposal.schema.json")
PROMPT=read(ROOT/"backend/prompts/planner.md")
def sha(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()

async def propose(context, round_no, attempt, *, mode=None, fixture=None, audit=None):
    cfg={**dotenv_values(ROOT/".env"),**os.environ}
    mode=mode or cfg.get("PLANNER_MODE","live")
    started=time.monotonic()
    provider=cfg.get("LLM_PROVIDER","openai")
    model=cfg.get("LLM_MODEL","")
    log=dict(time=datetime.now(timezone.utc).isoformat(),round=round_no,attempt=attempt,provider=provider,model=model,
             prompt_sha1=hashlib.sha1(PROMPT.encode()).hexdigest(),input_sha256s={k:sha(v) for k,v in context.items()},
             valid=False,errors=[],raw_output=None)
    try:
        if mode=="mock":
            if isinstance(fixture,(list,tuple)):
                fixture=fixture[min(attempt,len(fixture))-1]
            if not fixture:
                fixture="valid_quality" if context["request"]["goal"]=="quality" else "valid_safety" if context["request"]["issue"] else "valid_novel"
            log.update(provider="fixture",model="mock")
            plan=fixture if isinstance(fixture,dict) else load(FIXTURES/"proposals"/(fixture+".json"))
        else:
            data=json.dumps(context,ensure_ascii=False,separators=(",",":"))
            async with httpx.AsyncClient(timeout=120) as client:
                if provider=="openai":
                    schema={k:v for k,v in SCHEMA.items() if k!="$schema"}
                    res=await asyncio.wait_for(client.post("https://api.openai.com/v1/responses",headers={"Authorization":"Bearer "+cfg["OPENAI_API_KEY"]},
                        json=dict(model=model,instructions=PROMPT,input=data,store=False,
                                  text={"format":{"type":"json_schema","name":"city_proposal","schema":schema,"strict":True}})),120)
                    if res.is_error:
                        err=res.json().get("error",{})
                        raise RuntimeError(f"OpenAI {res.status_code} ({err.get('code')}, parameter {err.get('param')})")
                    body=res.json()
                    if body.get("status")!="completed":raise ValueError("Incomplete planner response")
                    if any(x.get("type")=="refusal" for out in body["output"] for x in out.get("content",[])):raise ValueError("Planner declined the proposal")
                    raw="".join(x.get("text","") for out in res.json().get("output",[]) for x in out.get("content",[]) if x.get("type")=="output_text")
                    log["raw_output"]=raw
                    plan=json.loads(raw)
                elif provider=="anthropic":
                    res=await client.post("https://api.anthropic.com/v1/messages",headers={"x-api-key":cfg["ANTHROPIC_API_KEY"],"anthropic-version":"2023-06-01"},
                        json=dict(model=model,max_tokens=4096,system=PROMPT,messages=[{"role":"user","content":data}],
                                  tools=[dict(name="propose_city",description="Submit a city change",input_schema=SCHEMA)],tool_choice={"type":"tool","name":"propose_city"}))
                    res.raise_for_status()
                    plan=next(v["input"] for v in res.json()["content"] if v["type"]=="tool_use")
                else:raise ValueError("Unsupported planner provider")
        log["raw_output"]=plan
        jsonschema.validate(plan,SCHEMA)
        log["valid"]=True
        return plan
    except Exception as exc:
        log["errors"]=[str(exc)]
        raise
    finally:
        log["duration_s"]=round(time.monotonic()-started,3)
        if audit is not None:audit.append(log)
        path=ROOT/"log"/("planner.jsonl" if mode=="live" else "planner-fixture.jsonl")
        with path.open("a") as f: print(json.dumps(log,ensure_ascii=False),file=f)
