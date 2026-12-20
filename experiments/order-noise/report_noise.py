"""Run from the noise directory with project Python. Partial results are descriptive."""
from engine import *
contract=sha('SHA256SUMS')
rows=[json.loads(p.read_text()) for p in sorted(Path('records').glob('*.json'))]
assert rows and len(set(r['id'] for r in rows))==len(rows)
assert all(r['contract']==contract for r in rows)
print('COMPLETE' if len(rows)==3200 else 'PREVIEW',len(rows))


def quality(r,u,j):
    s=r['scores'][u][j]
    if s['cp'] is None:
        return 100*float(s['mate']>0)
    return 100*chess.engine.Cp(s['cp']).wdl(model='sf16',ply=r['ply']).expectation()


def compare(r,d,j):
    u,v,z=[r['traces'][k][d][1] for k in ('0','2026122001','2026122002')]
    def pair(a,b):
        g=round(quality(r,a,j)-quality(r,b,j),8) if a!=b else 0
        return np.array([a!=b,g,abs(g),g>0,g<0,g>=25,g<=-25],float)
    return np.array([(pair(u,v)+pair(u,z))/2,pair(v,z)])


rng=np.random.default_rng(20261224)
for stage in ('development','validation'):
    group=[r for r in rows if r['split']==stage]
    for d in ('9','10'):
        ok=[r for r in group if all(d in t for t in r['traces'].values())]
        n=len(ok)
        if not n:continue
        print(stage,d,n,'incomplete',len(group)-n)
        w=np.vstack((np.ones(n),rng.multinomial(n,np.full(n,1/n),4000)))
        for j in (1,0):
            x=np.array([compare(r,d,j) for r in ok])
            for i,label in enumerate(('normal-minus-random','A-minus-B')):
                a=w@x[:,i,:]/n
                print(label,(1000000 if j else 200000),'change %, cost pp, abs pp, loss %, gain %, loss25 %, gain25 %')
                a*=np.array([100,1,1,100,100,100,100])
                print('point',a[0].round(4),'95%',np.percentile(a[1:],[2.5,97.5],axis=0).round(4))
