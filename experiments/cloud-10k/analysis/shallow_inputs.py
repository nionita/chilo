"""Freeze reusable full-history D2/D3 traces and Stockfish 1M scores."""
from pathlib import Path
import sys
import json
from deep_queue import collect
from pipeline import encode, require, package, verified, sha, SF, ENGINE

out = Path(sys.argv[1])
base = out.parent
pkg = base/'cloud-packages/chilo-fp-10k-20261221'
cfg,roots = package(pkg)
verified(out/'weights.bin',cfg['inputs']['weights.bin'])
for obj,digest in cfg['objects'].items():
    verified(base/'fp1-250-sprt-20261219/obj1/release-avx2'/obj,digest)
rows = []


def add(i,job,row,x,scores):
    require(row['root']==roots[i],i)
    zero = next(q for q in row['lanes'] if q['lane']==0)
    rows.append(dict(root=roots[i],d2=x['ref'][:9],d3=zero['trace'][:9],
                     scores={u:v[1] for u,v in scores.items()},ply=job['ply']))


selected = collect(base/'fp-margin-grid-20261221',add)
require(encode(selected)==(base/'fp-judge6m-20261222/queue.json').read_bytes(),'queue')
require(len(rows)==10000,'size')
with (out/'inputs.jsonl').open('xb') as f:
    for row in rows:
        f.write(encode(row)+b'\n')
print('verified roots',len(rows),'labels',sum(len(r['scores']) for r in rows),
      'depth 9 reusable D2/D3',*[sum(len(r[k])==9 for r in rows) for k in ('d2','d3')])
