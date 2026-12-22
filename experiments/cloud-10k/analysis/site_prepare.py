"""Rejoin verified controls, traces and existing 1M Stockfish labels."""
import json
from pathlib import Path
import random
import shutil
import sys
from deep_complete import QUEUE, read
from shallow_report import records
from pipeline import encode, sha, verified, require, package, SF, ENGINE, completed


def prepare(out):
    base = out.parent
    pkg = base/'cloud-packages/chilo-fp-10k-20261221'
    cfg,roots = package(pkg)
    deep = base/'fp-deep-analysis-20261222'
    contract = sha((deep/'SHA256SUMS').read_bytes())
    lines = verified(deep/'queue',QUEUE).splitlines()
    order = []
    skipped = []
    for line,(i,row,_) in zip(lines,records(base/'fp-shallow-20261222'),strict=True):
        key = sha(contract.encode()+line+encode(row))
        job = row['job'] = json.loads(line)
        data = read(deep/'records'/f'{i:04d}.json',key,row)
        root = roots[i]
        require(job['index']==i and job['id']==root['id'] and row['root']==root,i)
        if data['short'] or any(q['depth_limit'] for q in job['lanes']):
            skipped.append(i)
            continue
        lane = job['lanes'][1]
        trace = lane['trace']
        depths = sorted({len(completed(trace,320000)),len(trace)})
        require(lane['lane']==0 and 0<min(depths)<=max(depths)<=len(data['ref']),i)
        scores = row['scores']|data['scores']
        order.append(dict(index=i,root=root,trace=trace,depths=depths,ref=data['ref'],
                          scores={u:{k:q[k] for k in ('cp','mate','depth','nodes')} for u,q in scores.items()}))
    require(len(order)==9996,len(order))
    random.Random(20261222).shuffle(order)
    print('excluded',skipped)
    helper = base/'futility-results-20261221'
    for source,digest in [(pkg/'weights.bin',cfg['inputs']['weights.bin']),
                          (helper/'stockfish-16',SF),(helper/'engine.py',ENGINE)]:
        verified(source,digest)
        shutil.copy2(source,out/source.name)
    (out/'queue.jsonl').write_bytes(b''.join(encode(q)+b'\n' for q in order))


if __name__=='__main__':
    prepare(Path(sys.argv[1]))
