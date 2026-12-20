"""Descriptive pooled estimates, resampling both seeds and depths by root."""
from engine import *
rows=[json.loads(p.read_text()) for p in sorted(Path('records').glob('*.json'))]
assert len(rows)==3200 and all(r['contract']==sha('SHA256SUMS') for r in rows)
def quality(r,u,j):
    s=r['scores'][u][j]
    return 100*(float(s['mate']>0) if s['cp'] is None else chess.engine.Cp(s['cp']).wdl(model='sf16',ply=r['ply']).expectation())
rng=np.random.default_rng(20261225)
for split in ('development','validation'):
    group=[r for r in rows if r['split']==split]
    w=np.vstack([np.ones(len(group)),rng.multinomial(len(group),np.ones(len(group))/len(group),4000)])
    for ds in [('9',),('10',),('9','10')]:
        x=[]
        for r in group:
            g=[]
            for d in ds:
                if not all(d in t for t in r['traces'].values()):continue
                a,b,c=[r['traces'][k][d][1] for k in ('0','2026122001','2026122002')]
                for u in (b,c):
                    g.append([1,int(u!=a),round(quality(r,a,1)-quality(r,u,1),8) if u!=a else 0])
            z=np.array(g).reshape(-1,3)
            v=z[:,2]
            x.append([len(v),z[:,1].sum(),v.sum(),abs(v).sum(),sum(v>=25),sum(v<=-25),sum(abs(v)>=10),sum(abs(v[abs(v)>=10]))])
        n,m,s,h,l,a,b,t=(w@x).T
        print(split,ds,'loss/gain25',l[0],a[0])
        for k,r in zip(('change','net','severity','loss25 share','10+ share'),(100*m/n,s/n,h/m,100*l/np.where(l+a>0,l+a,np.nan),100*t/h)):
            print(k,np.round([r[0],*np.nanpercentile(r[1:],[2.5,97.5])],3))
