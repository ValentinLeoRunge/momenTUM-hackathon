"""Materialize the city cache from logged toolkit calls, optionally allowing relay misses."""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.pangeai import PangeAI
from backend.cache import collect

async def missing(tool, args):
    raise RuntimeError(f"Missing stored {tool} response. Resume collection through the relay.")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--offline",action="store_true")
    options=parser.parse_args()
    client=PangeAI(mode="relay",channel="c3",transport=missing if options.offline else None)
    data=asyncio.run(collect(client))
    print("Blocks:",len(data["blocks"]),"ref:",data["blocks_ref"])
