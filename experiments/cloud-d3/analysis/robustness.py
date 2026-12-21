"""Resample by root, including paired contrasts across budgets and margins."""
from engine import *
rng=np.random.default_rng(20261229)
def ci(z):
    return np.round([z[0],*np.percentile(z[1:],[2.5,97.5])],4)
samples={}
for p in sorted(Path('rows').glob('*.json')):
    r=json.load(open(p))
    if r['limits']:print(r['id'],r['limits'])
    if r['missing']:r['scores'].update(json.load(open(Path('direct')/p.name)))
    def quality(m):
        q=r['scores'][m][1]
        return 100*(float(q['mate']>0) if q['cp'] is None else chess.engine.Cp(q['cp']).wdl(model='sf16',ply=r['ply']).expectation())
    def change(t,k):
        a,b=t[k],t['off']
        u,v=a[-1][1],b[-1][1]
        return [len(a)-len(b),quality(u)-quality(v) if u!=v else 0,u!=v]
    samples.setdefault(r['split'],[]).append([[change(r['budgets'][str(b)],k) for k in ('0','174','750')] for b in (200000,500000,1000000)])
for stage,rows in samples.items():
    n=len(rows)
    w=np.vstack([np.ones(n),rng.multinomial(n,[1/n]*n,6000)])/n
    data=np.array(rows)
    for i,k in enumerate(('0','174','750')):
        x=data[:,:,i,1]
        print(stage,k,'200k minus 1M',ci(w@(x[:,0]-x[:,2])))
        for b,g in [('200k',x[:,0]),('all',x.mean(1))]:
            print(b,'signed gain, leave-one-out range, big wins/losses',ci(w@g),np.round((g.sum()-np.array([max(g),min(g)]))/(n-1),4),sum(g>=25),sum(g<=-25))
    for j in (1,2):
        print(stage,'200k zero minus',('174','750')[j-1],ci(w@(data[:,0,0,1]-data[:,0,j,1])))
