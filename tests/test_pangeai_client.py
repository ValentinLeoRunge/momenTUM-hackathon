import asyncio
import json
from pathlib import Path
import pytest
from backend.pangeai import PangeAI,canonical,atomic,unpack


def test_pending_pagination_cache_and_failure(tmp_path):
    requests=[]
    async def server(tool,args):
        requests.append(canonical(args))
        if args.get("fail"): raise ConnectionError("fixture failure")
        if len(requests)==1:return {"ok":True,"pending":["tile"],"retry_after_s":0}
        if "offset" not in args:return {"ok":True,"call_id":"first","payload":{"sites":["a"],"next_offset":1}}
        return {"ok":True,"call_id":"last","payload":{"sites":["b"],"next_offset":None}}
    async def run():
        client=PangeAI(root=tmp_path,mode="live",transport=server)
        args={"layers":["population"],"sites_ref":"fixture"}
        result=await client.call("read_sites",args)
        assert requests[0]==requests[1]
        assert [p["call_id"] for p in result]==["first","last"]
        assert result==await client.call("read_sites",args) and len(requests)==3
        assert result==await client.call("read_sites",args,rerun=True) and len(requests)==5
        with pytest.raises(RuntimeError):
            await client.call("read_sites",{"fail":True})
        rows=[json.loads(line) for line in client.log.read_text().splitlines()]
        assert rows[0]["pending"] and rows[0]["call_id"] is None
        assert rows[-1]["call_id"] is None
        assert all(r["duration_s"]>=0 and (client.responses/r["response"]).is_file() for r in rows)
    asyncio.run(run())


def test_four_concurrent_calls(tmp_path):
    active=peak=0
    async def server(tool,args):
        nonlocal active,peak
        active+=1
        peak=max(peak,active)
        await asyncio.sleep(.01)
        active-=1
        return {"ok":True,"call_id":str(args["i"]),"payload":{}}
    async def run():
        client=PangeAI(root=tmp_path,mode="live",transport=server)
        await asyncio.gather(*(client.call("save_shapes",{"i":i}) for i in range(15)))
    asyncio.run(run())
    assert peak==4


def test_relay_round_trip(tmp_path):
    async def run():
        c=PangeAI(root=tmp_path,mode="relay",channel="test")
        job=asyncio.create_task(c.call("list_layers",{"group":"hazard"}))
        while not c.relay.exists():await asyncio.sleep(.01)
        path=next(c.relay.glob("*.request.json"))
        req=json.loads(path.read_text())
        assert req["args"]=={"group":"hazard"} and req["channel"]=="test"
        atomic(path.with_name(path.name.replace(".request.",".response.")),{"ok":True,"call_id":"fixture","payload":{}})
        assert (await job)[0]["call_id"]=="fixture"
        assert list(c.relay.iterdir())==[]
    asyncio.run(run())


def test_client_uses_streamable_http(tmp_path,monkeypatch):
    """Exercise negotiation and the real SDK over an in-process MCP service."""
    import httpx2
    from mcp.server.mcpserver import MCPServer
    from backend.config import settings
    original=httpx2.AsyncClient
    srv=MCPServer("fixture")
    @srv.tool()
    def list_layers(group:str)->dict:
        return {"ok":True,"call_id":"http-receipt","payload":{"group":group}}
    app=srv.streamable_http_app(json_response=True,stateless_http=True)
    monkeypatch.setattr(settings,"pangeai_url","http://127.0.0.1:7777/mcp")
    monkeypatch.setattr(httpx2,"AsyncClient",lambda **kw:original(transport=httpx2.ASGITransport(app=app),**kw))
    async def run():
        async with app.router.lifespan_context(app):
            doc=(await PangeAI("live",root=tmp_path).call("list_layers",{"group":"hazard"}))[0]
            assert doc["payload"]["group"]=="hazard"
    asyncio.run(run())
