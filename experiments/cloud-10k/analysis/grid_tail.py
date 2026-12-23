"""Audit severe cells without counting repeated decisions as independent roots."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys
import chess.engine
import numpy as np
from grid_check import collect
from grid_finish import QUEUE,result
from grid_return import CAPS,traces
from pipeline import verified,require,sha,encode
from site_report import CONTRACT,read


def audit(g,site):
    split,phase,limit,_,x=collect(g,2)
    ok=~limit & np.isfinite(x[:,-1,:,1]).all(1)
    d=x[:,:,:,3]
    severe=abs(d)>=25
    lines=verified(g/'queue',QUEUE).splitlines()
    contract=verified(site/'contract.json',CONTRACT)
    jobs={json.loads(l)['index']:l for l in (site/'queue.jsonl').read_bytes().splitlines()}
    rows=[]
    for i in np.flatnonzero(ok & severe.any((1,2))):
        job=json.loads(lines[i])
        root=job['root']
        board=chess.Board(root['fen'])
        ref=result(g,lines[i],2)['ref']
        six={}
        if i in jobs:
            require(json.loads(jobs[i])['root']==root,i)
            r=read(site/'records'/f'{i:04d}.z',sha(contract+jobs[i]))
            six=read(site/'deep'/f'{i:04d}.z',sha(encode(r)))['scores']
        def u(m):
            q=six[m]
            return 100*(chess.engine.Cp(q['cp']).wdl(model='sf16',ply=board.ply()).expectation()
                        if q['cp'] is not None else float(q['mate']>0))
        pairs={}
        for b,j in zip(*np.where(severe[i])):
            t=traces(job['lanes'],CAPS[b])[j+1]
            a,z=ref[len(t)-1][1],t[-1][1]
            pairs[a,z]=d[i,b,j]
        checked=[(v,u(a)-u(z)) for (a,z),v in pairs.items() if a in six and z in six]
        total=d[i][severe[i]].sum()
        rows.append(dict(id=root['id'],split=split[i],phase=phase[i],pieces=board.occupied.bit_count(),
                    check=int(board.is_check()),cells=severe[i].sum(),unique=len(pairs),net=total,
                    both=int(min(pairs.values())<0<max(pairs.values())),checked=len(checked),
                    same=sum(a*b>0 for a,b in checked),persistent=sum(a*b>0 and abs(b)>=25 for a,b in checked),
                    capture=int(any(board.is_capture(chess.Move.from_uci(m)) for p in pairs for m in p)),
                    moves=' '.join(a+'/'+z for a,z in pairs)))
    require(len(rows)==275,len(rows))
    with (g/'tail.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    for s in ('dev','val'):
        rr=[r for r in rows if r['split']==s]
        print(s,len(rr),'positive negative tied',Counter(np.sign(r['net']) for r in rr))
        print({k:sum(r[k] for r in rr) for k in ('cells','unique','both','checked','same','persistent','capture','check')})
        print('checked roots',sum(r['checked']>0 for r in rr),'phase',Counter(r['phase'] for r in rr))
        for k in (0,1,5,10):
            mask=ok & (split==s)
            top=sorted(rr,key=lambda r:-abs(r['net']))[:k]
            ids={r['id'] for r in top}
            for i in np.flatnonzero(mask & severe.any((1,2))):
                if json.loads(lines[i])['id'] in ids:
                    mask[i]=False
            print('drop',k,d[mask].sum()/abs(d[mask]).sum())
    for p in np.unique(phase):
        mask=ok&(phase==p)
        print(p,mask.sum(),severe[mask].any((1,2)).sum())


if __name__=='__main__':
    audit(*map(Path,sys.argv[1:]))
