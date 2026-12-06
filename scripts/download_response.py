"""Fetch a file returned by a specific export, without exposing its signed URL in logs."""
import json, sys, subprocess
from pathlib import Path
path,name,tool=sys.argv[1:]
doc=json.loads(Path(path).read_text())
for i,item in enumerate(doc.get('files',[])):
    dest='data/raw/'+name+('' if i==0 else '_'+str(i))+('.geojson' if tool=='export_features' else '.tif')
    subprocess.run([sys.executable,'scripts/fetch.py',item['download_url'],dest,'--call_id',doc['call_id'],'--tool',tool],check=True)
