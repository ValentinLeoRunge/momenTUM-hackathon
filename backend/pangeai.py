"""One request path for MCP, a local file relay, and recorded test responses."""
import asyncio
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import urlsplit, urlunsplit
import uuid

from backend.config import ROOT, settings

DYNAMIC = {"get_analysis", "answer_prompts", "get_analysis_artifact"}
ANALYST = DYNAMIC | {"start_analysis"}

def canonical(args):
    return json.dumps(args, sort_keys=True, separators=(",", ":"))

def fingerprint(args):
    return hashlib.sha1(canonical(args).encode()).hexdigest()

def utc():
    return datetime.now(timezone.utc).isoformat()

def atomic(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as handle:
        json.dump(body, handle, ensure_ascii=False, sort_keys=True)
        handle.write("\n")
    os.replace(handle.name, path)

def redact(value):
    if isinstance(value, dict):
        return {k:redact(v) for k,v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value,str) and value.startswith("https://") and "?" in value:
        url=urlsplit(value)
        if any(x in url.query.lower() for x in ("signature","credential","token","expires","x-amz","policy","sig=")):
            return urlunsplit((url.scheme,url.netloc,url.path,"",""))
    return value

def unpack(result):
    if isinstance(result,dict):
        return result
    data=getattr(result,"structuredContent",None)
    if data is not None:
        return data
    text="\n".join(block.text for block in result.content if hasattr(block,"text"))
    try:
        return json.loads(text)
    except ValueError:
        return {"ok": False, "error": text[:1500]} if result.isError else {"text":text}

class PangeAI:
    def __init__(self,mode=None,*,root=ROOT,transport=None,deadline=600,channel=None):
        self.root=Path(root)
        self.mode=mode or settings.pangeai_mode
        self.channel=channel or os.getenv("PANGEAI_RELAY_CHANNEL","round")
        self.transport=transport
        self.deadline=deadline
        self.limit=asyncio.Semaphore(4)
        self.log=self.root/"log/calls.jsonl"
        self.responses=self.root/"log/responses"
        self.relay=self.root/"log/relay"

    def cached(self,tool,args):
        if tool in DYNAMIC or not self.log.exists(): return None
        key=fingerprint(args)
        for line in reversed(self.log.read_text().splitlines()):
            row=json.loads(line)
            if row.get("tool")==tool and row.get("args_hash")==key and not row.get("pending") and (row.get("call_id") or row.get("analysis_id")):
                if self.mode=="fixture" and row.get("mode")!="fixture":continue
                if self.mode!="fixture" and row.get("mode")=="fixture":continue
                path=self.responses/row["response"]
                if not path.is_file():continue
                if any(not (self.root / f).exists() for f in row.get("files",[])):continue
                return json.loads(path.read_text())
        return None

    async def _direct(self,tool,args):
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client
        # MCP 2 uses httpx2; older SDK releases use httpx.
        import mcp.client.streamable_http as streamable
        import httpx
        client_type=getattr(streamable,'httpx2',getattr(streamable,'httpx',httpx)).AsyncClient
        token=os.getenv("PANGEAI_TOKEN")
        headers={"Authorization":"Bearer "+token} if token else {}
        async with client_type(headers=headers,timeout=75) as http:
            async with streamable_http_client(settings.pangeai_url,http_client=http) as streams:
                async with ClientSession(streams[0],streams[1]) as session:
                    await session.initialize()
                    result=await session.call_tool(tool,arguments=args)
                    return unpack(result)

    async def _relay(self,tool,args):
        idx=uuid.uuid4().hex
        src=self.relay/f"{idx}.request.json"
        dst=self.relay/f"{idx}.response.json"
        atomic(src,{"tool":tool, "args":args, "channel":self.channel, "created":utc()})
        try:
            while not dst.exists(): await asyncio.sleep(.15)
            return json.loads(dst.read_text())
        finally:
            # Remove the transient body after it is received (it can hold signed links).
            src.unlink(missing_ok=True)
            dst.unlink(missing_ok=True)

    async def _send(self,tool,args):
        if self.transport: return unpack(await self.transport(tool,args))
        if self.mode=="live":return await self._direct(tool,args)
        if self.mode=="relay":return await self._relay(tool,args)
        if self.mode=="fixture":
            path=self.root/"tests/fixtures/pangeai"/f"{tool}-{fingerprint(args)}.json"
            if not path.is_file():raise ValueError(f"No recorded fixture for {tool} {fingerprint(args)}")
            return json.loads(path.read_text())
        raise ValueError(f"Unknown PangeAI mode {self.mode}")

    def _log(self,tool,args,body,started,duration,*,rerun=False,files=()):
        rid=body.get("call_id")
        aid=body.get("analysis_id") or args.get("analysis_id")
        if tool in ANALYST:
            rid=None
            aid=aid or (body.get("analysis") or {}).get("id")
        if rid and not re.fullmatch(r"[\w-]+",rid):raise ValueError("Invalid PangeAI receipt ID")
        name=(rid or ("attempt-"+uuid.uuid4().hex))+".json"
        self.responses.mkdir(parents=True,exist_ok=True)
        with self.log.open("a") as log:
            fcntl.flock(log,fcntl.LOCK_EX)
            if rerun and rid and (self.responses/name).exists():
                name=f"{rid}-rerun-{uuid.uuid4().hex}.json"
            row=dict(time=utc(),started_at=started,tool=tool,args=args,args_hash=fingerprint(args),mode=self.mode,
                     call_id=rid,analysis_id=aid,key_numbers={},files=list(files),rerun=rerun,pending=bool(body.get("pending")),
                     response=name,duration_s=round(duration,3))
            atomic(self.responses/name,redact(body))
            print(json.dumps(row,ensure_ascii=False),file=log,flush=True)

    async def _fetch(self,tool,body):
        import sys
        items = list(body.get("files",[]))
        if tool=="get_analysis_artifact" and body.get("download_url"):
            items.append(body)
        paths=[]
        for file in items:
            url=file.get("download_url")
            if not url:continue
            if urlsplit(url).scheme!="https": raise ValueError("Export has no HTTPS URL")
            ident=body.get("call_id") or file.get("artifact_id")
            if not ident or not re.fullmatch(r"[\w-]+",ident):raise ValueError("File lacks a valid receipt or artifact ID")
            dest=Path("data/raw/chat_exports")/(ident+"-"+Path(file["name"]).name)
            # The signed link is kept in the environment of this ephemeral download.
            env={**os.environ,"PANGEAI_TEMP_DOWNLOAD_URL":url}
            task=await asyncio.create_subprocess_exec(sys.executable,"scripts/fetch.py","@PANGEAI_TEMP_DOWNLOAD_URL",str(dest),
                            "--call_id",ident,"--tool",tool,cwd=self.root,env=env,stderr=asyncio.subprocess.DEVNULL)
            if await task.wait()!=0:raise RuntimeError(f"Download failed for {dest}")
            paths.append(str(dest))
        return paths

    async def _page(self,tool,args,rerun):
        if not rerun:
            cached=self.cached(tool,args)
            if cached is not None:return cached
        deadline=time.monotonic()+self.deadline
        while True:
            start=time.monotonic()
            timestamp=utc()
            async with self.limit:
                try:
                    body=await asyncio.wait_for(self._send(tool,args),max(.001,deadline-time.monotonic()))
                    if not isinstance(body,dict):raise ValueError("Expected a response object")
                except Exception as error:
                    self._log(tool,args,{"ok":False,"error_type":type(error).__name__},timestamp,time.monotonic()-start,rerun=rerun)
                    raise RuntimeError(f"{tool} transport failed ({type(error).__name__})") from error
                paths=[]
                try:
                    if body.get("files") or (tool=="get_analysis_artifact" and body.get("download_url")):
                        paths=await self._fetch(tool,body)
                finally:
                    self._log(tool,args,body,timestamp,time.monotonic()-start,rerun=rerun,files=paths)
            if body.get("ok") is False or body.get("error"):
                reason=body.get("error") or body.get("summary") or "tool refused"
                raise ValueError(f"{tool}: {str(reason)[:500]}")
            if not body.get("pending"):return body
            delay=float(body.get("retry_after_s") if body.get("retry_after_s") is not None else 1)
            if time.monotonic()+delay>=deadline:raise TimeoutError(f"Pending {tool} exceeded deadline")
            await asyncio.sleep(max(0,delay))

    async def call(self,tool,args,*,rerun=False):
        pages=[]
        args=dict(args)
        while True:
            body=await self._page(tool,args,rerun)
            pages.append(body)
            offset=(body.get("payload") or {}).get("next_offset")
            if offset is None or tool!="read_sites":return pages
            if offset<=args.get("offset",0):raise ValueError("PangeAI offset did not advance")
            args=dict(args,offset=offset)
