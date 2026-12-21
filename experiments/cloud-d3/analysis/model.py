"""Refit the development-only H, P, A, B and k. Grid limited to measured margins."""
from engine import *
import measured as m
rng=np.random.default_rng(20261222)
assert m.complete
margins=np.array([0,174,750])
def curve(y,family):
    scales=np.geomspace(10,10000,500)
    t=margins/scales[:,None]
    basis=np.exp(-t) if family=='exp' else 1/(1+t)
    ss=(basis**2).sum(1)
    dots=np.maximum(y@basis.T,0)
    i=(dots**2/ss).argmax(1)
    amp=dots[np.arange(len(y)),i]/ss[i]
    return amp[:,None]*basis[i],np.round([amp[0],scales[i[0]]],4)

def ci(z):
    return np.round(m.ci(z),4)
def summarize(stage):
    x=np.array([v for v,limit in m.data[stage] if not limit and np.isfinite(v).all()])
    print(stage,'complete roots excluding depth limits',len(x))
    n=len(x)
    w=np.vstack([np.ones(n),rng.multinomial(n,[1/n]*n,4000)])/n
    return (w@x.reshape(n,-1)).reshape(len(w),3,3,11)
def terms(x):
    h,p,g,c,a=[x[:,:,i] for i in [1,9,6,8,10]]
    k=g.sum(1)/h.sum(1)
    A=a.sum(1)/p.sum(1)
    B=c.sum(1)/a.sum(1)
    print('k A B, mean gain, mean cost',ci(k),ci(A),ci(B),ci(g.mean(1)),ci(c.mean(1)))
    return h,p,g-c,k,A,B
dev=summarize('development')
val=summarize('validation')
for b in [None,0,1,2]:
    print('budget',b)
    h,p,u,k,A,B=terms(dev.mean(1) if b is None else dev[:,b])
    vh,vp,vu,*_=terms(val.mean(1) if b is None else val[:,b])
    print('direct dev and val',u[0].round(4),vu[0].round(4))
    for family in ['exp','inv']:
        hh,hs=curve(h,family)
        pp,ps=curve(p,family)
        pred=hh*k[:,None]-pp*(A*B)[:,None]
        best=np.column_stack([np.zeros(len(pred)),pred]).argmax(1)
        print(family,'H',hs,'P',ps,'pred',pred[0].round(4),'bootstrap off 0 174 750',np.round(np.bincount(best[1:],minlength=4)/4000,3))
