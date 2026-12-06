"""Verify every active ledger term against its source and check the saved state chain."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from jsonschema import validate,ValidationError
from backend.files import ROOT,load
from backend.store import Store,valid_slug

def main():
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--all",action="store_true");g.add_argument("--utopia")
    p.add_argument("--workspace",type=Path,default=ROOT)
    a=p.parse_args()
    root=a.workspace/"twin/public/data/utopias"
    s=Store(root,a.workspace/"log/utopia-work",a.workspace/"log/responses")
    try:
        if a.all:
            index=load(root/"index.json") if (root/"index.json").exists() else []
            validate(index,load(ROOT/"schemas/utopia_index.schema.json"))
            if index!=s.index():raise ValueError("Published index differs from saved metadata")
            slugs=[m["slug"] for m in index]
        else:slugs=[a.utopia]
        for slug in slugs:
            folder=root/valid_slug(slug)
            s.validate_saved(folder,slug)
        print(f"Verified {len(slugs)} saved utopia ledgers")
    except (OSError,KeyError,ValueError,IndexError,ValidationError) as exc:p.exit(1,str(exc)+"\n")

if __name__=="__main__":main()
