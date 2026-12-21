"""Cross-check proxy response on timed D1 and D2 policies."""
from engine import *
rng=np.random.default_rng(20261221)
for folder,key in [('futility-d1-depth-benefit-20261219','250'),('futility-d2-17-20261219','300')]:
    path=Path('..')/folder
    contract=sha(path/'receipt.json')
    for split,n in [('development',2000),('validation',1200)]:
        observations=[]
        for i in range(n):
            r=json.load(open(path/split/f'{i:05}.json'))
            assert r['contract']==contract
            def point(u):
                q=r['scores'][u][1]
                return 100*(float(q['mate']>0) if q['cp'] is None else chess.engine.Cp(q['cp']).wdl(model='sf16',ply=r['ply']).expectation())
            costs=[]
            for b in ('200000','500000','1000000'):
                t=r['fixed'][b]
                h,_,u,_=t['base']
                d,_,v,_=t[key]
                costs.extend((d-h,point(v)-point(u) if u!=v else 0))
            observations.append(costs)
        w=np.vstack([np.ones(n),rng.multinomial(n,[1/n]*n,4000)])/n
        x=(w@observations).reshape(len(w),3,2)
        print(key,split,'depth/net by budget followed by mean')
        for z in [*x.transpose(1,0,2),x.mean(1)]:
            print(np.column_stack([z[0],np.percentile(z[1:],[2.5,97.5],axis=0).T]).round(4).tolist())
