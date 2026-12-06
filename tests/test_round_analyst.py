import asyncio
from contextlib import nullcontext
from types import SimpleNamespace

from backend.files import load, write
from backend.round_analyst import _BACKGROUND, planner_ideas, with_analyst

REQUEST = {"goal": "safety", "issue": "wildfire", "text": "Improve escape routes", "constraints": {}}


class Client:
    def __init__(self, root):
        self.root = root
        self.begin = asyncio.Event()
        self.release = asyncio.Event()
        self.calls = []

    async def call(self, tool, args, **kwargs):
        self.calls.append((tool, args))
        if tool == "start_analysis":
            self.begin.set()
            await self.release.wait()
            return [{"analysis_id": "remote"}]
        return [{"analysis_id": "remote", "status": "done", "digest": {"analysis":
                 "Provide an accessible path toward Cerro Alegre. The screening covers 12 homes."}}]


def test_wait_is_bounded_and_late_answer_joins_accepted_round(tmp_path):
    async def scenario():
        client = Client(tmp_path)
        draft = tmp_path / "draft"
        initial = {"head": 0, "rounds": []}
        write(draft / "state.json", initial)
        store = SimpleNamespace(lease=nullcontext, state=lambda: load(draft / "state.json"), draft=draft)
        notes = []
        def stage(*args):
            raise AssertionError("A late analyst result must preserve the current job stage")
        stage.analyst_message = notes.append

        async def feedback():
            await asyncio.wait_for(client.begin.wait(), timeout=1)
            return {"based_on_round": 0, "findings": []}

        reply, ids = await asyncio.wait_for(with_analyst(feedback, client=client, request=REQUEST, state=initial,
            headlines=[], stage=stage, enabled=True, store=store, wait_s=.01), timeout=.5)
        assert reply["findings"] == [] and len(ids) == 1
        accepted = {"head": 1, "rounds": [{"state_ref": "accepted-shape", "analysis_ids": ids, "request": REQUEST}]}
        write(draft / "state.json", accepted)
        write(draft / "rounds/1/feedback.json", reply)
        client.release.set()
        await asyncio.gather(*list(_BACKGROUND))
        assert load(draft / "state.json")["rounds"][0]["analysis_ids"] == ["remote"]
        new = load(draft / "rounds/1/feedback.json")["findings"]
        assert new and new[0]["source"] == "analyst"
        assert notes[-1].startswith("PangeAI analyst screening")
        cleaned = planner_ideas(new)
        assert "12" not in cleaned[0]["text"] and "Cerro Alegre" in cleaned[0]["text"]
        assert "12" in new[0]["text"]
    asyncio.run(scenario())


def test_late_answer_ignored_after_branch_replaced(tmp_path):
    async def scenario():
        client = Client(tmp_path)
        request = dict(REQUEST)
        current = {"head": 1, "rounds": [{"request": request, "analysis_ids": ["different-ticket"], "state_ref": "a"}]}
        store = SimpleNamespace(lease=nullcontext, state=lambda: current, draft=tmp_path)
        async def feedback():
            return {"based_on_round": 0, "findings": []}
        await with_analyst(feedback, client=client, request=request, state={"head": 0, "rounds": []},
                           headlines=[], stage=lambda *a: None, enabled=True, store=store, wait_s=0)
        client.release.set()
        await asyncio.gather(*list(_BACKGROUND))
        assert not (tmp_path / "rounds/1/feedback.json").exists()
    asyncio.run(scenario())


def test_accepted_ideas_and_brief_feed_next_round_excluding_undone_branch(tmp_path):
    async def scenario():
        client = Client(tmp_path)
        client.release.set()
        brief = {"id": "brief", "source": "analyst", "kind": "idea", "issue": None, "block_ids": [],
                 "hexes": [], "place_names": [], "metrics": {}, "text": "Add a community escape path."}
        write(tmp_path / "twin/public/data/utopias/_cache/analyst_brief.json", {"findings": [brief]})
        for aid in ("accepted", "undone"):
            write(tmp_path / f"log/analyst/{aid}.json", {"analysis_id": aid, "analysis": {"chat_id": aid},
                  "status": "done", "digest": {"analysis": "Provide an accessible public escape corridor here."}})
        state = {"head": 1, "rounds": [{"analysis_ids": ["accepted"], "state_ref": "shape-a"},
                                        {"analysis_ids": ["undone"], "state_ref": "shape-b"}]}
        async def feedback():
            return {"based_on_round": 1, "findings": []}
        result, ids = await with_analyst(feedback, client=client, request=REQUEST, state=state,
                                         headlines=["Built an accessible road"], stage=lambda *a: None,
                                         enabled=True, wait_s=.5)
        assert ids == ["remote"]
        assert {f["id"] for f in result["findings"]} == {"brief", "analyst_accepted_0", "analyst_remote_0"}
        args = client.calls[0][1]
        assert "shape-a" in args["message"] and "shape-b" not in args["message"]
        assert "Built an accessible road" in args["message"]
        assert "Improve escape routes" in args["message"]
    asyncio.run(scenario())
