"""Cache the optional city screening separately from toolkit measurements."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.analyst import Analyst
from backend.config import settings
from backend.geoio import CACHE, read, save
from backend.pangeai import PangeAI

QUESTION = ("For each worst-case hazard in Valparaíso and for green space, heat and energy: "
            "where are the worst places (named cerros, quebradas, hexes), and which concrete "
            "measures would you place where, including unusual ones?")

async def collect():
    path = CACHE / "analyst_brief.json"
    if path.exists() and read(path)["status"] in {"completed", "succeeded", "done"}:
        return
    record = {"status": "disabled", "analysis_id": None, "findings": []}
    if settings.analyst:
        analyst = Analyst(PangeAI(channel="c3"))
        aid = await analyst.ask(QUESTION)
        result = await analyst.poll(aid)
        record.update(status=result["status"], analysis_id=aid)
        if result["status"] != "needs_user_approval":
            record["findings"] = analyst.ideas(result)
    save(path, record)

if __name__ == "__main__":
    asyncio.run(collect())
