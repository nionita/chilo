"""Same-depth symmetry diagnostics. Arguments: primary build path and output CSV."""
import csv
import json
from pathlib import Path
import sys
import numpy as np
from factor_damage import sample

BANDS = [(0,1),(1,5),(5,10),(10,25),(25,101),(0,101)]
FIELDS = 'depth stage judge band roots losses gains loss_pct lo hi root_pct cost cost_lo cost_hi B B_lo B_hi'.split()


def analyze(x, w, j, labels, writer):
    changed = x[...,0].reshape(len(x),-1)
    # sf16 WDL scores are discrete. Avoid floating boundary misclassification.
    g = np.round(x[...,j].reshape(len(x),-1), 8)
    total = w@changed.sum(1)
    assert np.all(total>0)
    print(*labels, 'changes',int(total[0]),'ties',int(((changed>0)&(g==0)).sum()))
    bands = []
    signs = []
    for low,high in BANDS:
        mask = (abs(g)>=low)&(abs(g)<high)&(g!=0)
        n = mask.sum(1)
        support = n>0
        losses = ((g>0)&mask).sum(1)
        signed = (g*mask).sum(1)
        absolute = (abs(g)*mask).sum(1)
        sums = w@np.column_stack([losses,n,signed,absolute])
        assert (sums[:,1]>0).all()
        def ci(a):
            return [a[0],*np.percentile(a[1:],[2.5,97.5])]
        label = 'all' if low==0 and high==101 else f'{low}-{high}' if high<101 else '25+'
        result = [*labels,label,int(support.sum()),int(losses.sum()),int(n.sum()-losses.sum()),
                  *ci(100*sums[:,0]/sums[:,1]),100*np.mean(losses[support]/n[support]),
                  *ci(sums[:,2]/total),*ci(sums[:,2]/sums[:,3])]
        writer.writerow([round(v,5) if isinstance(v,float) else v for v in result])
        signs.append(2*losses-n)
        bands.append(np.array([n.sum(),signed.sum(),absolute.sum()]))
    np.testing.assert_allclose(np.sum(bands[:-1],axis=0),bands[-1],atol=1e-7)
    assert bands[-1][0]==np.count_nonzero(g)
    # Whole-root sign reversal is a stronger null than balanced marginal counts.
    signs = np.column_stack(signs[:-1])
    signs = signs[np.any(signs!=0,axis=1)]
    scales = np.sqrt((signs**2).sum(axis=0))
    observed = np.max(abs(signs.sum(axis=0))/scales)
    rng = np.random.default_rng(20261223)
    hits = 0
    for _ in range(20):
        draws = rng.choice([-1.,1.],size=(1000,len(signs)))
        hits += (np.max(abs(draws@signs)/scales,axis=1)>=observed-1e-10).sum()
    print('max sign test across five bands',round((1+hits)/20001,4))


def transitions(x):
    a,b = np.round(x[...,1:],8).reshape(-1,2).T
    for low,high in [(10,25),(25,101)]:
        pick=(abs(b)>=low)&(abs(b)<high)
        same=(abs(a)>=low)&(abs(a)<high)
        print('1M band',low,'N, same band, opposite, tied at 200k',
              pick.sum(),(pick&same).sum(),(pick&(a*b<0)).sum(),(pick&(a==0)).sum())
    for z in (a,b):
        tail=abs(z)>=10
        print('10+ loss fraction and signed contribution',
              round(np.mean(z[tail]>0),4),round(z[tail].sum()/x[...,0].sum(),4))
    both=(abs(b)>=25)&(abs(a)>=25)
    print('25+ both: losses, gains, flipped',sum(b[both]>0),sum(b[both]<0),sum(a[both]*b[both]<0))


def main(build, output):
    rng = np.random.default_rng(20261222)
    with output.open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(FIELDS)
        for depth,name in [(2,'futility-d2-17-20261219'),(1,'futility-d1-depth-benefit-20261219')]:
            folder=build/name
            m=[int(k) for k in json.loads((folder/'receipt.json').read_text())['lanes'][1:]]
            for stage in ('development','validation'):
                x,w,_=sample(folder,stage,m,rng)
                transitions(x)
                for j in (2,1):
                    analyze(x,w,j,[depth,stage,1000000 if j==2 else 200000],writer)


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
