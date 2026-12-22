"""Cross-level transfer on full-history root clusters, all incremental margins zero."""
from pathlib import Path
import sys
import json
import chess.engine
import numpy as np
from shallow import read, PAIRS
from model import bootstrap, bounds
from pipeline import encode, require, sha


def records(folder):
    contract = sha((folder/'SHA256SUMS').read_bytes())
    for i,line in enumerate((folder/'inputs.jsonl').read_bytes().splitlines()):
        row = json.loads(line)
        data = read(folder/'records'/f'{i:04d}.json',sha(contract.encode()+line),row)
        require(all(len(t)==9 for t in data['traces'].values()),i)
        require(not row['scores'].keys() & data['scores'].keys(),i)
        row['scores'].update(data['scores'])
        yield i,row,data['traces']


def measure(folder):
    values = []
    for i,r,t in records(folder):
        def u(move):
            q = r['scores'][move]
            require(q['pv'][0]==move and q['nodes']>0,i)
            if q['cp'] is None:
                return 100.*(q['mate']>0)
            return 100*chess.engine.Cp(q['cp']).wdl(model='sf16',ply=r['ply']).expectation()
        x = np.zeros((3,7,3))
        for k,(a,b) in enumerate(PAIRS):
            for d,(p,q) in enumerate(zip(t[a][2:],t[b][2:])):
                if p[1]!=q[1]:
                    g = u(p[1])-u(q[1])
                    x[k,d] = [1,g,abs(g)]
        values.append((r['root']['split'],r['root']['phase'],x))
    require(len(values)==10000,'size')
    return map(np.array,zip(*values))


def B(z):
    return np.divide(z[...,1],z[...,2],out=np.full_like(z[...,2],np.nan),where=z[...,2]>0)


def interval(v):
    if not np.isfinite(v[0]):
        return 'undefined'
    return np.round([v[0],*np.nanpercentile(v[1:],[2.5,97.5])],4)


def main(folder):
    split,phase,x = measure(folder)
    dev,val = [bootstrap(x[split==s],phase[split==s],4000,20261222+i)
               for i,s in enumerate(('dev','val'))]
    allrows = .6*dev+.4*val
    contrasts = []
    for k in range(3):
        for d in range(7):
            y = allrows[:,k,d]
            print(k+1,d+3,round(y[0,0]*10000),interval(B(y)),
                  'dev/val',np.round([B(v[0,k,d]) for v in (dev,val)],3),'D',round(y[0,1],4))
        for offset in sorted({0,k-2}):
            start = 2+offset
            early = B(allrows[:,k,start:start+2].sum(1))
            late = B(allrows[:,k,start+2:start+4].sum(1))
            if offset==k-2:
                contrasts.append(early-late)
            print('contrast',k+1,'from',start+3,interval(early-late))
    for k in (0,1):
        print('D3 minus',k+1,interval(contrasts[2]-contrasts[k]))
    for depths in [range(5,8),range(6,8)]:
        results = []
        for method in ('constant','depth','distance','zero'):
            errors = []
            for k in range(3):
                for d in depths:
                    pred = np.zeros(len(dev))
                    if method!='zero':
                        pred = B(sum(dev[:,j].sum(1) if method=='constant' else
                                     dev[:,j,d-3+(j-k if method=='distance' else 0)]
                                     for j in range(3) if j!=k))
                    errors.append(pred-B(val[:,k,d-3]))
            rmse = np.sqrt(np.mean(np.square(errors),axis=0))
            results.append(rmse)
            print(depths,method,interval(rmse),'finite',np.isfinite(rmse).sum())
        print('distance minus depth',interval(results[2]-results[1]))


if __name__=='__main__':
    main(Path(sys.argv[1]))
