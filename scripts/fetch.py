import argparse
import fcntl
import json
import os
import tempfile
from pathlib import Path
import requests
from receipts import digest, manifest, utc

p=argparse.ArgumentParser()
p.add_argument('url')
p.add_argument('dest',type=Path)
p.add_argument('--call_id',required=True)
p.add_argument('--tool',required=True)
a=p.parse_args()
if a.url == '@PANGEAI_TEMP_DOWNLOAD_URL':
    a.url = os.environ['PANGEAI_TEMP_DOWNLOAD_URL']
a.dest.parent.mkdir(parents=True,exist_ok=True)
with tempfile.NamedTemporaryFile(dir=a.dest.parent, suffix='.part',delete=False) as f:
    tmp=Path(f.name)
    try:
        with requests.get(a.url,stream=True,timeout=120) as response:
            response.raise_for_status()
            for chunk in response.iter_content(1024*1024):
                f.write(chunk)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
with manifest.open('r+') as f:
    fcntl.flock(f,fcntl.LOCK_EX)
    records=json.load(f)
    tmp.replace(a.dest)
    record=dict(path=str(a.dest),call_id=a.call_id,tool=a.tool,sha256=digest(a.dest),bytes=a.dest.stat().st_size,fetched_at=utc())
    records=[r for r in records if r['path']!=str(a.dest)]+[record]
    f.seek(0)
    json.dump(sorted(records,key=lambda r:r['path']),f,indent=2)
    f.truncate()
