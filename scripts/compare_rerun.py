import json,sys
from pathlib import Path
from receipts import rows,responses
from pick_rerun import pick
seed=int(sys.argv[1])
reruns=[r for r in rows() if r['rerun'] and r['call_id']]
report=['# Independent receipt checks','',f'Seed {seed}. Five keys from distinct original calls.','','| Key | Expected | Reproduced | Original receipt | Re-run receipt | Match |','|---|---:|---:|---|---|---|']
ok=True
for check in pick(5,seed):
    r=next(r for r in reversed(reruns) if r['args']==check['args'] and r['tool']==check['tool'])
    val=json.loads((responses/r['response']).read_text())
    for k in check['source'].split(': ',1)[1].split('.'):
        val=val[int(k)] if isinstance(val,list) else val[k]
    match=val==check['expected']
    ok &= match
    report.append(f"| {check['key']} | {check['expected']} | {val} | {check['old']} | {r['call_id']} | {'✓' if match else '✗'} |")
r=next(r for r in reversed(reruns) if r['tool']=='check_city' and 'official_ref' not in r['args'])
d=json.loads((responses/r['response']).read_text())
pop=d['payload']['population_check']['passes']
haz=d['payload']['hazard_check']['passes']
report+=['',f"Official lock repeat {r['call_id']} on data version {d['data_version']}. Population passes: {pop}. Hazard count passes: {haz}."]
Path('docs/qa/rerun.md').write_text('\n'.join(report)+'\n')
if not(ok and pop and haz):raise SystemExit(1)
