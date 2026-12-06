import argparse
import fcntl
import hashlib
import json
from pathlib import Path
from receipts import log, responses, utc, write
from archive_export import public_record

p = argparse.ArgumentParser()
for field in ('tool','args','response'):
    p.add_argument('--'+field, required=True)
for field in ('call_id','started_at','files','key_numbers'):
    p.add_argument('--'+field)
for field in ('rerun','pending'):
    p.add_argument('--'+field, action='store_true')
a = p.parse_args()
body = json.loads(Path(a.response).read_text())
rid = a.call_id or body.get('call_id')
now = utc()
args = json.loads(a.args)
key = hashlib.sha1(json.dumps(args,sort_keys=True,separators=(',',':')).encode()).hexdigest()
name = rid or ('pending-' + now.replace(':','-'))
if Path(name).name != name:
    raise ValueError('Invalid receipt ID')
row = dict(time=now, started_at=a.started_at or now, tool=a.tool,args=args,args_hash=key,call_id=rid,
           key_numbers=json.loads(a.key_numbers or '{}'),files=(a.files or '').split(',') if a.files else [],
           rerun=a.rerun,pending=a.pending,response=name+'.json')
with log.open('a') as out:
    fcntl.flock(out, fcntl.LOCK_EX)
    write(responses / row['response'],public_record(body))
    out.write(json.dumps(row,ensure_ascii=False)+'\n')
