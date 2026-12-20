from engine import *
rng=np.random.default_rng(20261227)
for stage in ('development','validation'):
    rows=[]
    for f in sorted(Path('joined').glob('*.json')):
        r=json.loads(f.read_text())
        if r['split']!=stage or any('10' not in t for t in r['traces'].values()):continue
        if (Path('extra')/f.name).exists():r['scores'].update(json.loads((Path('extra')/f.name).read_text()))
        def q(u):
            s=r['scores'][u][1]
            return 100*(float(s['mate']>0) if s['cp'] is None else chess.engine.Cp(s['cp']).wdl(model='sf16',ply=r['ply']).expectation())
        def pair(a,b,d):
            n,u,s=r['traces'][a][d]
            m,v,_=r['traces'][b][d]
            return [n,m,q(u)-q(v) if u!=v else 0,abs(s)>28800]
        ms=[k for k in r['traces'] if k.startswith('d3-')]
        pairs=[('0','300'),('0','450'),('0','d3-174')]+[('300',k) for k in ms]
        rows.append([[pair(a,b,d) for d in ('9','10')] for a,b in pairs])
    x=np.array(rows)
    w=np.vstack([np.ones(len(x)),rng.multinomial(len(x),np.full(len(x),1/len(x)),4000)])/len(x)
    def report(g):
        z=w@g
        return np.round([z[0],*np.percentile(z[1:],[2.5,97.5])],4)
    print(stage,'equal margin mean cost',report(x[:,3:,:,2].mean(axis=(1,2))))
    for i,k in enumerate(pairs):
        if k[1] not in ('300','450','d3-174','d3-500','d3-750','d3-2000'):continue
        a,b,g,_=x[:,i].mean(1).T
        keep=a<=np.quantile(a,.99)
        print(k,'cost',report(g),'node reduction all, median, excluding top 1%',np.round([100*(1-b.sum()/a.sum()),100*np.median(1-b/a),100*(1-b[keep].sum()/a[keep].sum())],2))
