import argparse,json,random
from receipts import rows,numbers
def pick(n,seed):
    rng=random.Random(seed)
    vals=json.loads(numbers.read_text())
    log={r['call_id']:r for r in rows() if r['call_id'] and not r['rerun']}
    by_id={}
    for key,record in vals.items():
        by_id.setdefault(record['call_id'],[]).append(key)
    selected=[]
    for rid in rng.sample(sorted(by_id),n):
        key=rng.choice(sorted(by_id[rid]))
        selected.append(dict(key=key,old=rid,tool=log[rid]['tool'],args=log[rid]['args'],expected=vals[key]['value'],source=vals[key]['source']))
    return selected
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--n',type=int,default=5)
    p.add_argument('--seed',type=int,required=True)
    a=p.parse_args()
    print(json.dumps(pick(a.n,a.seed),ensure_ascii=False))
