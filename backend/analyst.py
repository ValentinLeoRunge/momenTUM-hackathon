"""Optional geographic screening. All findings live outside the numerical ledger."""
import asyncio
import re
import time

from .config import settings
from .pangeai import atomic, redact

APPROVAL_MESSAGE = "Needs your approval in PangeAI"

class Analyst:
    def __init__(self, client):
        self.client=client

    async def ask(self,message,chat_id=None):
        args={"message":message,"mode":"work"}
        chat_id=chat_id or settings.analyst_chat_id
        if chat_id:
            args["chat_id"]=chat_id
        reply=(await self.client.call("start_analysis",args))[0]
        return reply["analysis_id"]

    async def poll(self,analysis_id,*,timeout=None):
        """Only answer neutral clarification or methodology prompts. Never approve a plan."""
        deadline=time.monotonic()+(settings.analyst_wait_s if timeout is None else timeout)
        answered=set()
        delay=1
        while True:
            result=(await self.client.call("get_analysis",{"analysis_id":analysis_id},rerun=True))[0]
            result=redact(result)
            record=dict(result,analysis_id=analysis_id)
            info=result.get("analysis") or {}
            status=info.get("status") or result.get("status","unknown")
            state=result.get("state") or {}
            prompts=state.get("open_prompts") or []
            terminal=False
            action=None
            if any(p.get("kind") not in {"clarification","methodology"} for p in prompts):
                status="needs_user_approval"
                terminal=True
            elif prompts:
                for prompt in prompts:
                    if prompt.get("prompt_id") in answered: continue
                    action=neutral_answer(prompt)
                    if action is None:
                        status="needs_user_input"
                        terminal=True
                    break
            elif status in {"completed","complete","succeeded","success","failed","cancelled","canceled","error","finished","done"}:
                terminal=True
            elif status=="waiting_for_input":
                status="needs_user_input"
                terminal=True
            record["status"]=status
            atomic(self.client.root/"log/analyst"/(analysis_id+".json"),record)
            if terminal:return record
            if action:
                await self.client.call("answer_prompts",{"analysis_id":analysis_id,**action},rerun=True)
                answered.add(next(iter(action.values()))["prompt_id"])
            remaining=deadline-time.monotonic()
            if remaining<=0:return record
            await asyncio.sleep(min(delay,remaining))
            delay=min(10,delay*1.6)

    def ideas(self,record):
        return ideas(record)

    async def hex_table(self,record):
        aid=record.get("analysis_id") or (record.get("analysis") or {}).get("analysis_id")
        for f in record.get("artifacts",[]):
            if "parquet" in str([f.get("name"),f.get("format"),f.get("mime_type")]).lower():
                artifact_id=f.get("artifact_id") or f.get("id")
                if artifact_id:
                    await self.client.call("get_analysis_artifact",{"analysis_id":aid,"artifact_id":artifact_id},rerun=True)
                    rows=self.client.log.read_text().splitlines()
                    import json
                    for line in reversed(rows):
                        row=json.loads(line)
                        if row["tool"]=="get_analysis_artifact" and row["args"].get("artifact_id")==artifact_id and row.get("files"):
                            return self.client.root/row["files"][0]
        return None


def neutral_answer(prompt):
    kind=prompt.get("kind")
    pid=prompt.get("prompt_id")
    if not pid:return None
    if kind=="methodology":
        return {"methodology":{"prompt_id":pid,"mode":"fresh"}}
    if kind!="clarification":return None
    answers={}
    for question in prompt.get("questions",[]):
        qid=question.get("id")
        if not qid:return None
        # Only select a clearly identified neutral option. Do not decide area, anchors or plans.
        options=question.get("options") or []
        selected=next((o for o in options if "fresh" in o.get("label","").lower() or o.get("id")=="opt_explore"),None)
        if selected:
            answers[qid]=[selected["id"]] if question.get("type")=="multi_choice" else selected["id"]
        elif question.get("type") in {"text","free_text","open_text","short_text"}:
            answers[qid]="Use the original city, requested hazard and available evidence. Label any unresolved uncertainty."
        else:return None
    return {"clarification":{"prompt_id":pid,"answers":answers}} if answers else None


def ideas(record):
    """Keep screening values attributed to the analysis; retain only cited observations."""
    digest=record.get("digest") or {}
    aid=record.get("analysis_id") or (record.get("analysis") or {}).get("analysis_id")
    if not aid or not isinstance(digest,dict):return []
    findings=[]
    def append(text,places=(),hexes=(),metrics=None):
        if not text:return
        findings.append(dict(id="analyst_"+aid+"_"+str(len(findings)),source="analyst",kind="idea",issue=None,
            block_ids=[],hexes=list(hexes),place_names=list(places),metrics=metrics or {},text=text[:950]))
    summary=digest.get("resultSummary") or {}
    for i,table in enumerate(summary.get("tables") or []):
        if not isinstance(table,dict):continue
        for j,row in enumerate((table.get("rows") or [])[:15]):
            if isinstance(row,list):
                columns=[c.get("key",c.get("name","")) if isinstance(c,dict) else str(c) for c in table.get("columns",[])]
                fields=list(zip(columns,row)); paths={c:str(k) for k,(c,_) in enumerate(fields)}
            elif isinstance(row,dict):
                fields=list(row.items()); paths={k:k for k,_ in fields}
            else:continue
            locations=[];hexes=[];labels=[];metrics={}
            for key,v in fields:
                key=str(key)
                if isinstance(v,str) and re.fullmatch(r"8[0-9a-f]{14}",v):hexes.append(v)
                elif isinstance(v,str):
                    labels.append(v)
                    if any(tag in key.lower() for tag in ("place","cerro","location","name","neighb")):locations.append(v)
                elif type(v) in (int,float):
                    metrics[key]=dict(value=v,unit="analyst screening",analysis_id=aid,source_path=f"digest.resultSummary.tables.{i}.rows.{j}.{paths[key]}")
            append(" · ".join(labels),locations,hexes,metrics)
    text=digest.get("analysis") or ""
    if isinstance(text,str):
        for paragraph in re.split(r"\n\s*\n",text):
            paragraph=paragraph.strip()
            if len(paragraph)>35 and len(findings)<32:
                places=re.findall(r"\b(?:Cerro|Quebrada)\s+[A-ZÁÉÍÓÚÑ][\wáéíóúñ-]*(?: [A-ZÁÉÍÓÚÑ][\wáéíóúñ-]*)?",paragraph)
                append(paragraph,places,re.findall(r"\b8[0-9a-f]{14}\b",paragraph))
    return findings[:32]
