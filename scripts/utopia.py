"""Manage the same local utopia snapshots as the live API."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.cache import load_cache
from backend.config import settings
from backend.store import Store

def main():
    parser=argparse.ArgumentParser()
    commands=parser.add_subparsers(dest="action",required=True)
    save=commands.add_parser("save");save.add_argument("--name",required=True);save.add_argument("--slug")
    for action in ("load","delete"):commands.add_parser(action).add_argument("slug")
    commands.add_parser("list")
    a=parser.parse_args();store=Store()
    try:
        with store.lease():
            if a.action=="save":result=store.save(a.name,a.slug,model=settings.llm_model,version=load_cache()["data_version"])
            elif a.action=="load":result=store.load_named(a.slug)
            elif a.action=="delete":result=store.delete(a.slug)
            else:result=store.index()
        print(json.dumps(result,ensure_ascii=False))
    except (RuntimeError,ValueError,OSError) as exc:parser.exit(1,str(exc)+"\n")
if __name__=="__main__":main()
