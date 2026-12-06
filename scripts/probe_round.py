"""Exercise one structured planner call with the real baseline, without accepting a round."""
import asyncio
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.cache import load_cache
from backend.candidates import suggest
from backend.feedback import build_feedback
from backend.files import BASE, load
from backend.planner import propose
from backend.round_engine import planner_context
from backend.ledger import baseline

async def main():
    request=dict(goal="safety",issue=None,text="protect the upper cerros from fire without moving the historic core",
                 constraints=dict(max_relocated_share=None,keep_historic_core=True))
    numbers=load(BASE/"numbers.json");cache=load_cache();sites=suggest(issue="wildfire")
    feedback=build_feedback(request,{"head":0,"rounds":[]},[],cache,sites,numbers)
    context=planner_context(request,None,feedback,sites,cache,baseline(numbers),numbers,[])
    log=[]
    proposal=await propose(context,1,1,mode="live",audit=log)
    print(f"{len(cache['blocks'])} blocks, {len(sites)} suggested sites, {len(proposal['interventions'])} interventions, {log[0]['duration_s']} seconds, schema valid.")
    if log[0]["duration_s"]>120:raise SystemExit("Planner exceeded two minutes")

if __name__=="__main__":asyncio.run(main())
