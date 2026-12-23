"""Exploratory paired tests of deep-grid signed damage, fixed 1M judge."""
import json
from pathlib import Path
import sys
import numpy as np
from grid_check import collect
from grid_return import CAPS, M, traces
from grid_finish import QUEUE
from pipeline import verified, require
from model import bootstrap, bounds


def panel(d, phase, depth):
    def totals(x):
        return x.reshape(len(d),-1).sum(1)
    groups = {'pool': totals(d)[:,None], 'margin': d.sum(1),
              'budget': d.sum(2), 'cells': d.reshape(len(d),-1),
              'deep': d[:,-1],
              'phase': totals(d)[:,None]*(phase[:,None]==np.unique(phase)),
              'depth': np.stack([totals(d*(mask[:,:,None])) for mask in
                                  (depth<=9,depth==10,depth>=11)],1)}
    return groups


def contrasts(y):
    i,j = np.triu_indices(y.shape[1],1)
    return y[:,i]-y[:,j]


def test(y):
    # Under a common B all pair differences vanish. Center jointly.
    delta = contrasts(y)
    se = delta[1:].std(0,ddof=1)
    require(np.all(se>0),'degenerate contrasts')
    observed = abs(delta[0]/se).max()
    null = abs((delta[1:]-delta[0])/se).max(1)
    return (1+(null>=observed).sum())/len(y)


def power(y,n):
    # Approximate independent-root size at 80% power, two-sided alpha .05.
    return np.ceil(n*(2.802*y[1:].std(ddof=1)/np.array([.05,.10]))**2).astype(int)


def main(folder):
    split,phase,limit,_,x = collect(folder,2)
    ok = ~limit & np.isfinite(x[:,-1,:,1]).all(1)
    rows = [json.loads(line) for line in verified(folder/'queue',QUEUE).splitlines()]
    require(len(set(r['root']['start_fen'] for r in rows))==len(rows),'opening overlap')
    depth = np.array([[len(traces(r['lanes'][:1],b)[0]) for b in CAPS] for r in rows])[ok]
    d = x[ok,:,:,3]
    split,phase = split[ok],phase[ok]
    require(np.isfinite(d).all(),'missing')
    totals = np.column_stack([d.sum((1,2)),abs(d).sum((1,2))])
    estimates = []
    for i,s in enumerate(('dev','val')):
        mask = split==s
        tmp = bootstrap(totals[mask],phase[mask],4000,20261227+i)
        estimates.append(tmp[:,0]/tmp[:,1])
        print(s,bounds(estimates[-1]))
        for severe in (False,True):
            part = np.where((abs(d[mask])>=25)==severe,d[mask],0)
            print('severe',severe,'contribution',part.sum()/totals[mask,1].sum(),
                  'roots',np.any(part!=0,axis=(1,2)).sum())
    print('split gap',bounds(estimates[0]-estimates[1]))
    print(len(d),np.unique(phase),M,CAPS)
    a = panel(d,phase,depth)
    b = panel(abs(d),phase,depth)
    z = np.stack([np.column_stack(list(t.values())) for t in (a,b)],2)
    draws = bootstrap(z,np.char.add(split,phase),4000,20261226)
    y = draws[:,:,0]/draws[:,:,1]
    require(np.isfinite(y).all(),'empty cell')
    out = {}
    start = 0
    for name,v in a.items():
        end = start+v.shape[1]
        q = out[name] = y[:,start:end]
        if name=='pool':
            print(name,bounds(q[:,0]),'SE',q[1:].std(),'N',power(q[:,0],len(d)))
        else:
            print(name,'common B p',test(q))
            if name!='cells':
                print('B',q[0].round(4))
                for s in ('dev','val'):
                    print(s,(v[split==s].sum(0)/b[name][split==s].sum(0)).round(4))
        start=end
    deep=out['deep']
    spread=np.ptp(deep[1:]-deep[0],axis=1)
    print('deep range',np.ptp(deep[0]),'null 5/50/95',np.percentile(spread,[5,50,95]))
    for name,r in [('deep zero',deep[:,0]),('deep 50-zero',deep[:,1]-deep[:,0]),
                   ('budget last-first',out['budget'][:,-1]-out['budget'][:,0]),
                   ('depth high-low',out['depth'][:,2]-out['depth'][:,0])]:
        print(name,bounds(r),'N',power(r,len(d)))


if __name__=='__main__':
    main(Path(sys.argv[1]))
