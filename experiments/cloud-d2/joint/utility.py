from utility_data import rows, missing, at, budgets
import numpy as np
import csv
import chess.engine

rng=np.random.default_rng(20261228)
data={'development':[],'validation':[]}
for f,root,r,t in rows():
    assert not missing(r,t)
    m=np.array(sorted(int(k[3:]) for k in t if k.startswith('d3-')))
    ref=t['300']
    def gap(a,b):
        if a==b:return np.zeros(2)
        return values[a]-values[b]
    def points(s):
        return 100*(float(s['mate']>0) if s['cp'] is None else chess.engine.Cp(s['cp']).wdl(model='sf16',ply=r['ply']).expectation())
    values={u:np.array(list(map(points,ss))) for u,ss in r['scores'].items()}
    obs=[]
    for b in budgets:
        h=at(ref,b)
        arr=[]
        for k in m:
            a=t[f'd3-{k}']
            d=at(a,b)
            u,v,z=ref[h][1],ref[d][1],a[d][1]
            gain=gap(v,u)
            cost=gap(v,z)
            assert max(abs(gain-cost-gap(z,u)))<1e-8
            arr.append([int(d)-int(h),v!=z,*gain,*cost,*abs(cost),d=='10',h=='10',u!=z])
        obs.append(arr)
    data[r['split']].append(obs)


def ci(a):
    return np.round([a[0],*np.percentile(a[1:],[2.5,97.5])],4)


def fit(y,kind):
    scales=np.geomspace(10,10000,500)
    z=m/scales[:,None]
    F=np.exp(-z) if kind=='exp' else 1/(1+z)
    norm=(F*F).sum(1)
    dot=np.maximum(0,y@F.T)
    ix=(dot**2/norm).argmax(1)
    return (dot[np.arange(len(y)),ix]/norm[ix])[:,None],scales[ix,None]


def calc(a,s,x,kind):
    return a*(np.exp(-x/s) if kind=='exp' else 1/(1+x/s))


def summary(x,j):
    h,p,g,c,a=[x[:,:,k] for k in (0,1,2+j,4+j,6+j)]
    A=a.sum(1)/p.sum(1)
    B=c.sum(1)/a.sum(1)
    rate=g.sum(1)/h.sum(1)
    print('A B gain/ply',ci(A),ci(B),ci(rate))
    return h,p,g,c,a,A[:,None],B[:,None],rate[:,None]


def rmse(a,b):
    return np.sqrt(np.mean((a-b)**2,axis=1))


def boot(x):
    n=len(x)
    w=np.vstack([np.ones(n),rng.multinomial(n,np.full(n,1/n),3000)])/n
    return (w@x.mean(axis=1).reshape(n,-1)).reshape(len(w),len(m),-1)


with open('utility.csv','w') as stream:
    writer=csv.writer(stream)
    writer.writerow('judge sample m depth P G D A B U low high'.split())
    samples=[]
    for stage,source in data.items():
        x=np.array(source)
        print(stage,len(x),'reference reaches 10',x[:,: ,0,9].mean(0))
        print('depth change per budget for 174',x[:,:,list(m).index(174),0].mean(0))
        samples.append(boot(x))
    for j in (1,0):
        print('judge',[200000,1000000][j])
        h,p,g,c,a,A,B,k=summary(samples[0],j)
        vh,vp,vg,vc,va,*_=summary(samples[1],j)
        for stage,stats in zip(data,[(h,p,g,c,a),(vh,vp,vg,vc,va)]):
            H,P,G,C,L=stats
            for i,margin in enumerate(m):
                writer.writerow([j,stage,margin,H[0,i],P[0,i],G[0,i],C[0,i],L[0,i]/P[0,i],C[0,i]/L[0,i],*ci(G[:,i]-C[:,i])])
        for kind in ('exp','inv'):
            ha,hs=fit(h,kind)
            pa,ps=fit(p,kind)
            print(kind,'h,p',*[round(t[0,0],5) for t in (ha,hs,pa,ps)])
            print('RMSE H P',ci(rmse(calc(ha,hs,m,kind),vh)),ci(rmse(calc(pa,ps,m,kind),vp)))
            # Weighted least squares for B against log margin, weighting by absolute movement.
            t=np.log1p(m/100)
            center=(a@t)/a.sum(1)
            slope=((c@t)-center*c.sum(1))/((a@(t*t))-center**2*a.sum(1))
            print('B slope',ci(slope))
            for model in ('constant','linear','zero'):
                def predict(z):
                    imbalance=B if model=='constant' else 0 if model=='zero' else np.clip(B+slope[:,None]*(np.log1p(z/100)-center[:,None]),-1,1)
                    return k*calc(ha,hs,z,kind)-A*imbalance*calc(pa,ps,z,kind)
                grid=np.arange(0,2001,5)
                pred=predict(grid)
                opt=grid[pred.argmax(1)]
                on=pred.max(1)>0
                ix=predict(m)[0].argmax()
                print(model,'grid',opt[0] if on[0] else 'off','off%',round(100*(1-on.mean()),1),
                      'enabled percentiles',np.percentile(opt[on],[2.5,50,97.5]),'tested',m[ix],
                      'pred',round(predict(m)[0,ix],4),'val',ci((vg-vc)[:,ix]),'RMSE',ci(rmse(predict(m),vg-vc)))
        print('raw and null RMSE',ci(rmse(g-c,vg-vc)),ci(rmse(0,vg-vc)))

for stage,source in data.items():
    x=np.array(source)
    usable=x[:,:,:,8:10].max(axis=(2,3))==0
    print(stage,'no lane reached ceiling',usable.sum(axis=0))
    for k in [0,174,300,500,750,1000,2000]:
        v=x[:,:,list(m).index(k)]
        u=v[:,:,3]-v[:,:,5]
        print(k,'net by budget',u.mean(0).round(3),'uncapped subset',round(u[usable].mean(),4))

for stage,source in data.items():
    x=np.array(source)
    w=np.vstack([np.ones(len(x)),rng.multinomial(len(x),np.full(len(x),1/len(x)),3000)])/len(x)
    print(stage,'200k Chilo, 1M judge')
    for margin in (0,174,300,600,750):
        v=x[:,0,list(m).index(margin)]
        print(margin,'depth, G, D, U',ci(w@v[:,0]),ci(w@v[:,3]),ci(w@v[:,5]),ci(w@(v[:,3]-v[:,5])))
