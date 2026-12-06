"""Write receipt-backed public numbers."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.files import BASE,RESPONSES,load,lookup,write
from scripts.receipts import rows,verify

def write_variant_numbers(path,values):
    if Path(path).resolve()==(BASE/"numbers.json").resolve():
        raise ValueError("A variant must have its own numbers file")
    write(path,values)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("key")
    for field in ("value","unit","source","call_id"):
        parser.add_argument("--"+field,required=True)
    parser.add_argument("--note")
    parser.add_argument("--numbers",type=Path,default=BASE/"numbers.json")
    a=parser.parse_args()
    try:value=json.loads(a.value)
    except ValueError:value=a.value
    entry=dict(value=value,unit=a.unit,source=a.source,call_id=a.call_id)
    if a.note:entry["note"]=a.note
    try:
        verify(entry,{r["call_id"] for r in rows()})
        if a.numbers.resolve()!=(BASE/"numbers.json").resolve():
            if lookup(load(RESPONSES/(a.call_id+".json")),a.source.split(": ",1)[-1])!=value:
                raise ValueError("Number differs from its source path")
    except (KeyError,IndexError,ValueError) as exc:parser.exit(1,str(exc)+"\n")
    data=load(a.numbers) if a.numbers.exists() else {}
    data[a.key]=entry
    write(a.numbers,data)

if __name__=="__main__":main()
