"""Run in the extra-quiet directory. Positive gaps favor the trial."""
import json, hashlib
from pathlib import Path
import numpy as np
import chess.engine

def point(s,ply):
    return 100*(float(s['mate']>0) if s['cp'] is None else chess.engine.Cp(s['cp']).wdl(model='sf16',ply=ply).expectation())

rng=np.random.default_rng(20261221)
folder=Path('../futility-d2-17-20261219')
contract=hashlib.sha256((folder/'receipt.json').read_bytes()).hexdigest()
for stage,n in [('development',2000),('validation',1200)]:
    rows=[]
    for f in sorted((folder/stage).glob('*.json')):
        r=json.loads(f.read_text())
        assert r['contract']==contract
        b=r['fixed']['500000']
        d,_,m,s=b['base']
        assert len(b)==18 and r['ref'][str(d)][1:]==[m,s]
        unstable=r['ref'][str(d-1)][1]!=r['ref'][str(d-2)][1]
        def gap(u,v):
            if u==v:return 0
            return point(r['scores'][u][1],r['ply'])-point(r['scores'][v][1],r['ply'])
        g=[];same=[];changed=[]
        for k,(h,_,u,_) in b.items():
            if k=='base':continue
            g.append(gap(u,m))
            changed.append(u!=m)
            if str(h) in r['ref']:same.append(gap(u,r['ref'][str(h)][1]))
        rows.append([unstable,d<=8,abs(s)<=150,any(changed),min(g)<=-10,max(g)>=10,min(g),max(g),len(same),min(same,default=0)<=-10,sum(changed),sum(x<=-10 for x in g),sum(x>=10 for x in g),unstable or m!=r["ref"][str(d-1)][1]])
    assert len(rows)==n
    x=np.array(rows)
    print(stage,'totals',x.sum(0),'both signs',sum(x[:,4]*x[:,5]))
    for j in (0,1,2,13):
        groups=[x[x[:,j]==v] for v in (0,1)]
        for t in groups:
            print(j,len(t),'changes,loss,gain,same loss,changed pairs,bad,good',t[:,[3,4,5,9,10,11,12]].sum(0).astype(int))
        # Sample whole roots, keeping the 17 correlated lanes together.
        def rates(t):
            a=t[:,[4,5,9,11,10]]
            w=rng.multinomial(len(a),np.full(len(a),1/len(a)),3000)
            z=w@a
            return np.column_stack((z[:,:3]/len(a),z[:,3]/z[:,4]))
        diff=rates(groups[1])-rates(groups[0])
        print('diff pp CI',np.percentile(diff*100,[2.5,97.5],axis=0).round(2))

if len(list(Path('judge4m').glob('*.json')))!=33:raise SystemExit('awaiting 4M')
data=[]
for f in sorted(Path('validation').glob('*.json')):
    r=json.loads(f.read_text())
    a,b,c=[r['lanes'][k]['fixed'] for k in ('2+','2-450','2-300')]
    u,v=a[2],b[2]
    if u==v:
        data.append([0,0,0])
        continue
    deep=json.loads((Path('judge4m')/f.name).read_text())['scores']
    def points(k):
        return np.array([point(s,r['ply']) for s in r['scores'][k]+[deep[k]]])
    g=points(u)-points(v)
    data.append(g)
    if max(abs(g))>=10:
        print(r['id'],a[0],b[0],u,v,c[2],g.round(2),[deep[k]['cp'] for k in (u,v)])
a=np.array(data)
assert len(a)==450
w=np.column_stack([rng.multinomial(150,np.full(150,1/150),5000) for _ in range(3)])
print('means',a.mean(0),'intervals',np.percentile(w@a/450,[2.5,97.5],axis=0))
print('gross downside',np.minimum(a,0).sum(0),'upside',np.maximum(a,0).sum(0))
