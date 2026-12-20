from engine import *
rng=np.random.default_rng(20261226)
rows=[]
for path in sorted(Path('joined').glob('*.json')):
    r=json.loads(path.read_text())
    extra=Path('extra')/path.name
    if extra.exists():r['scores'].update(json.loads(extra.read_text()))
    rows.append(r)
assert len(rows)==len(set(r['id'] for r in rows))==3200
names=['noise','300','450']+[k for k in rows[0]['traces'] if k.startswith('d3-')]

def metrics(r,d,j):
    t={k:v[d] for k,v in r['traces'].items()}
    def point(u):
        s=r['scores'][u][j]
        return 100*(float(s['mate']>0) if s['cp'] is None else chess.engine.Cp(s['cp']).wdl(model='sf16',ply=r['ply']).expectation())
    def pair(k):
        a,u,_=t['300' if k.startswith('d3-') else '0']
        b,v,_=t[k]
        g=round(point(u)-point(v),8) if u!=v else 0
        return np.array([a-b,a,u!=v,g,abs(g),g>=25,g<=-25,abs(g)>=10])
    return np.array([(pair('2026122001')+pair('2026122002'))/2]+[pair(k) for k in names[1:]])

with open('summary.csv','w') as f:
    out=csv.writer(f)
    keys='saved changed cost abs severity loss25 gain25 tail10 cost_minus_noise abs_minus_noise'.split()
    out.writerow(['stage','depth','judge','n','lane']+[k+s for k in keys for s in ('','_lo','_hi')])
    for stage in ['development','validation']:
        group=[r for r in rows if r['split']==stage]
        for ds in [('9',),('10',),('9','10')]:
            ok=[r for r in group if all(d in t for t in r['traces'].values() for d in ds)]
            n=len(ok)
            print(stage,ds,n,'/',len(group))
            w=np.vstack([np.ones(n),rng.multinomial(n,[1/n]*n,4000)])/n
            for j in (1,0):
                x=np.array([np.mean([metrics(r,d,j) for d in ds],axis=0) for r in ok])
                z=(w@x.reshape(n,-1)).reshape(len(w),len(names),-1)
                a,b,c,g,h,l,p,q=z.transpose(2,0,1)
                results=[100*a/b,100*c,g,h,h/np.where(c>0,c,np.nan),100*l,100*p,100*q,g-g[:,0:1],h-h[:,0:1]]
                for i,k in enumerate(names):
                    vals=[y for col in results for y in [col[0,i],*np.nanpercentile(col[:,i][1:],[2.5,97.5])]]
                    out.writerow([stage,'+'.join(ds),[200000,1000000][j],n,k,*np.round(vals,5)])
