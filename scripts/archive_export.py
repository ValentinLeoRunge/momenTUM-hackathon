"""Strip expiring download signatures from Git archives; keep the original in /tmp."""
import json
from urllib.parse import urlsplit,urlunsplit
from receipts import responses,write

def public_record(value):
    if isinstance(value,dict): return {k:public_record(v) for k,v in value.items()}
    if isinstance(value,list): return [public_record(v) for v in value]
    if isinstance(value,str) and value.startswith('https://cdn.pangeai.com/') and '?' in value:
        url=urlsplit(value)
        return urlunsplit((url.scheme,url.netloc,url.path,'',''))
    return value
if __name__=='__main__':
    for path in responses.glob('*.json'):
        doc=json.loads(path.read_text())
        clean=public_record(doc)
        if clean!=doc: write(path,clean)
