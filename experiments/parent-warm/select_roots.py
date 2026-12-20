from pathlib import Path
import hashlib,json,random,chess
from collections import Counter
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
prior=Path('../futility-local-risk-100-20261217')
pool=Path('../futility-depth1-extended-20261218')
old={r['root']['id']:r['root'] for r in map(json.loads,Path('../futility-random-propagation-100-20261217/results.jsonl').read_text().splitlines())}
known=[dict(r,history=old[r['root']],sample='bridge') for r in map(json.loads,(prior/'results.jsonl').read_text().splitlines()) if r['baseline']['depth']==10]
assert len(known)==94
hashes={l.split()[1]:l.split()[0] for l in (pool/'results-final.sha256').read_text().splitlines()}
roots=json.load(open(pool/'roots.json'))['roots']
keys=['game_id','opening_id','fen','start_fen']
def key(r,k):return chess.Board(r[k]).epd() if k.endswith('fen') else r[k]
used={k:{key(r,k) for r in old.values()} for k in keys}
ids=list(range(len(roots)));random.Random(2026122001).shuffle(ids)
counts=Counter();new=[];short=[]
for i in ids:
    r=roots[i];phase=r['phase']
    if counts[phase]>=100 or any(key(r,k) in used[k] for k in keys):continue
    f=f'development/{i:05}.json'
    assert sha(pool/f)==hashes[f]
    data=json.load(open(pool/f));assert data['id']==r['id']
    baseline=data['runs']['base']
    if baseline['depth']!=10:
        short.append(r['id']);continue
    assert not any(baseline['cuts'])
    for k in keys:used[k].add(key(r,k))
    counts[phase]+=1
    new.append(dict(root=r['id'],baseline=baseline,sample='expansion',history=r,source=f,sha256=None))
assert len(new)==300 and len(set(r['root'] for r in known+new))==394
print(counts,short)
with open('roots.json','x') as out:json.dump(dict(seed=2026122001,short=short,records=known+new),out)
