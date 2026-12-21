from engine import *
rng=np.random.default_rng(20261231)
complete=Path('results.sha256').exists()
print('attribution complete',complete)
lanes=['0','174','750']
data={}
for f in sorted(Path('rows').glob('*.json')):
    r=json.load(open(f));s=r['scores']
    if r['missing']:s.update(json.load(open(Path('direct')/f.name)))
    ref=r['budgets']['1000000']['off']
    if complete:
        ext=json.load(open(Path('extended')/f.name))
        s.update(ext['scores'])
        path=Path('refs')/f.name
        if path.exists():ref=json.load(open(path))
    def point(u,j):
        q=s[u][j]
        return 100*(float(q['mate']>0) if q['cp'] is None else chess.engine.Cp(q['cp']).wdl(model='sf16',ply=r['ply']).expectation())
    def diff(a,b):
        return [point(a,j)-point(b,j) for j in (0,1)] if a!=b else [0,0]
    samples=[]
    for b in ('200000','500000','1000000'):
        t=r['budgets'][b];h=len(t['off']);u=t['off'][-1][1]
        arr=[]
        for k in lanes:
            d=len(t[k]);z=t[k][-1][1]
            extra=[np.nan]*6
            if complete and d<=len(ref):
                v=ref[d-1][1]
                g=diff(v,u);c=diff(v,z)
                assert np.allclose(np.array(g)-c,diff(z,u))
                extra=[*g,*c,v!=z,abs(c[1])]
            arr.append([h,d-h,u!=z,*diff(z,u),*extra])
        samples.append(arr)
    data.setdefault(r['split'],[]).append((samples,bool(r['limits'])))
assert sum(map(len,data.values()))==3200
def ci(x):
    return [x[0],*np.percentile(x[1:],[2.5,97.5])]
with open('measured.csv','w') as stream:
    writer=csv.writer(stream)
    keys='base_depth added_depth changed net200 net1m G200 G1m D200 D1m P abs A B'.split()
    writer.writerow(['stage','budget','margin','n','n_attr']+[k+s for k in keys for s in ('','_lo','_hi')])
    for stage in ['development','validation']:
        x=np.array([v for v,c in data[stage]])
        ok=np.array([not c for v,c in data[stage]])
        n=len(x)
        w=np.vstack([np.ones(n),rng.multinomial(n,[1/n]*n,4000)])
        for label,y in [('all',x.mean(1)),('200k',x[:,0]),('500k',x[:,1]),('1M',x[:,2])]:
            for i,k in enumerate(lanes):
                a=y[:,i]
                valid=np.isfinite(a[:,5])
                means=(w@a[:,:5]/n).T.tolist()
                if complete:
                    z=(w@np.nan_to_num(a[:,5:])/(w@valid)[:,None]).T
                    means.extend([*z,z[5]/z[4],z[3]/z[5]])
                writer.writerow([stage,label,k,n,valid.sum(),*np.round([v for m in means for v in ci(m)],6)])
                if label=='all':
                    print(stage,k,'depth, net on nonlimit',a[ok][:,[1,4]].mean(0).round(4),'attribution',valid.sum())
