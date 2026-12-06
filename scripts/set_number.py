import argparse
import json
from receipts import numbers, rows, verify, write

p=argparse.ArgumentParser()
p.add_argument('key')
for field in ('value','unit','source','call_id'):
    p.add_argument('--'+field,required=True)
p.add_argument('--note')
a=p.parse_args()
try:
    value=json.loads(a.value)
except ValueError:
    value=a.value
entry=dict(value=value,unit=a.unit,source=a.source,call_id=a.call_id)
if a.note:
    entry['note']=a.note
try:
    verify(entry,{r['call_id'] for r in rows()})
except ValueError as e:
    p.exit(1,str(e)+'\n')
data=json.loads(numbers.read_text())
data[a.key]=entry
write(numbers,data)
