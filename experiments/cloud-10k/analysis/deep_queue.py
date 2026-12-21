"""Select every equal-depth disagreement from the frozen 320k grid."""
import json
from pathlib import Path
import sys
import numpy as np
import adjacent
from pipeline import encode, jobs, load, require, sha, verified

M = np.array([0,50,100,174,300,450,600,750])


def collect(folder, observe=None):
    old = folder.parent/'fp-10k-analysis-20261221'
    adj = folder.parent/'fp-adjacent-20261221'
    receipt = json.loads((folder/'receipt').read_bytes())
    entries = json.loads(verified(adj/'manifest.json',receipt['adjacent']))
    lines = verified(folder/'inputs.jsonl',receipt['inputs']).splitlines()
    contract = sha((folder/'runner/SHA256SUMS').read_bytes())
    result = []
    for i,(job,e,line) in enumerate(zip(jobs(old),entries,lines,strict=True)):
        name = f'{i:04d}.json'
        row = json.loads(line)
        x = json.loads((folder/'records'/name).read_bytes())
        check = x.pop('checksum')
        require(sha(encode(x))==check and x['key']==sha(contract.encode()+line)
                and job['id']==x['id']==e['id'] and not x['short'],i)
        prior = load(old/name,job)
        require(sha(encode(prior))==e['source'],i)
        scores = prior['scores']
        if e['moves']:
            scores.update(adjacent.read(adj/name,sha(encode(e)),e['moves']))
        require(sorted(scores)==row['known'] and not scores.keys() & x['scores'].keys(),i)
        scores.update(x['scores'])
        if observe is not None:
            observe(i,job,row,x,scores)
        choices = set()
        lanes = row['lanes'][1:]+x['lanes']
        require(sorted(q['lane'] for q in lanes)==M.tolist(),i)
        for q in lanes:
            for a,b in zip(x['ref'][3:12],q['trace'][3:12]):
                if a[1]!=b[1]:
                    choices.update([a[1],b[1]])
        if choices:
            moves = sorted(choices)
            adjacent.check({u:scores[u] for u in moves},moves)
            result.append(dict(index=i,root=row['root'],moves=moves,grid_checksum=check))
    require(len(result)==2958 and sum(len(r['moves']) for r in result)==7098,'population')
    return result


if __name__=='__main__':
    out = Path(sys.argv[1])
    selected = collect(out.parent/'fp-margin-grid-20261221')
    with (out/'queue.json').open('xb') as f:
        f.write(encode(selected))
    print(len(selected),'roots, 7098 distinct moves with both earlier labels')
