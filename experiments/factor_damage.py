"""Argument: primary checkout build directory. Outputs diagnostics for the reused samples."""
import sys
import hashlib
import json
from pathlib import Path
import numpy as np
from compare_futility_models import quality


def sample(folder, stage, margins, rng):
    n = 2000 if stage == 'development' else 1200
    contract = hashlib.sha256((folder/'receipt.json').read_bytes()).hexdigest()
    source = 'roots.json' if stage == 'development' else 'validation.json'
    roots = json.loads((folder/source).read_text())['roots']
    assert len(roots) == n
    values = np.zeros((n,len(margins),3,3))
    for i,root in enumerate(roots):
        r = json.loads((folder/stage/f'{i:05}.json').read_text())
        assert r['id']==root['id'] and r['contract']==contract
        for b,budget in enumerate(('200000','500000','1000000')):
            fixed = r['fixed'][budget]
            for k,m in enumerate(margins):
                h,_,move,_ = fixed[str(m)]
                if str(h) not in r['ref']:
                    values[i,k,b] = np.nan
                    continue
                ref = r['ref'][str(h)][1]
                if move!=ref:
                    values[i,k,b] = [1]+[quality(r,ref,j)-quality(r,move,j) for j in (0,1)]
    # Common roots across every margin and budget, no independence assumption within roots.
    keep = np.isfinite(values).all(axis=(1,2,3))
    x = values[keep]
    size = len(x)
    w = np.vstack((np.ones(size),rng.multinomial(size,np.full(size,1/size),4000)))
    print(stage,size,'omitted',n-size,'roots changing',int(x[:,:,:,0].any(axis=(1,2)).sum()))
    p = w@x[:,:,:,0].mean(axis=2)/size
    print('rates %',(100*p[0]).round(2))
    print('counts',x[:,:,:,0].sum(axis=(0,2)).astype(int))
    return x,w,p


def ci(z):
    return np.round([z[0],*np.percentile(z[1:],[2.5,97.5])],4)


def rmse(a,b):
    return np.sqrt(np.mean((a-b)**2,axis=1))


def fit(m,p,kind):
    scales = np.geomspace(5,5000,600)
    z = m/scales[:,None]
    basis = np.exp(-z) if kind=='exp' else 1/(1+z)
    if kind=='stretch':
        scales=np.repeat(np.geomspace(10,3000,70),25)
        power=np.tile(np.linspace(.2,1.4,25),70)
        basis=np.exp(-(m/scales[:,None])**power[:,None])
    norm = (basis**2).sum(axis=1)
    proj = p@basis.T
    idx = np.argmax(proj**2/norm,axis=1)
    amp = proj[np.arange(len(idx)),idx]/norm[idx]
    if kind=='stretch':print('power',ci(power[idx]))
    print(kind,'amplitude,scale',ci(amp),ci(scales[idx]))
    return amp[:,None]*basis[idx]


def summary(data,j,m):
    x,w,p=data
    g=x[:,:,:,j]
    cost=w@g.mean(axis=2)/len(x)
    loss=w@np.maximum(g,0).mean(axis=2)/len(x)
    total=p.sum(axis=1)
    c=cost.sum(axis=1)/total
    l=loss.sum(axis=1)/total
    print('conditional signed,loss,gain',ci(c),ci(l),ci(l-c))
    # Changed-pair weighted linear severity versus log margin.
    t=np.log1p(m/100)
    center=p@t/total
    slope=(cost@t-center*cost.sum(axis=1))/((p@(t*t))-total*center**2)
    absolute=2*loss-cost
    ab_slope=(absolute@t-center*absolute.sum(axis=1))/((p@(t*t))-total*center**2)
    print('slope',ci(slope),'abs slope',ci(ab_slope))
    print('absolute by margin',np.divide(absolute[0],p[0],out=np.full(len(m),np.nan),where=p[0]>0).round(2))
    print('signed by budget',(g.sum(axis=(0,1))/x[:,:,:,0].sum(axis=(0,1))).round(3))
    denominator=np.where(p[0]>0,p[0],np.nan)
    print('signed by margin',(cost[0]/denominator).round(2))
    print('loss by margin',(loss[0]/denominator).round(2))
    # Fixed symmetric thresholds for sensitivity, never remove roots.
    count = x[:,:,:,0].sum(axis=(1,2))
    tail = np.abs(g)>=10
    print('large swings: roots, pairs, share of absolute, share of squares',
          tail.any(axis=(1,2)).sum(),tail.sum(),
          round(abs(g[tail]).sum()/abs(g).sum(),4),round((g[tail]**2).sum()/(g**2).sum(),4))
    print('clipped signed',[(cap,ci((w@np.clip(g,-cap,cap).sum(axis=(1,2)))/(w@count))) for cap in (5,10,20)])
    print('absolute severity',ci(2*l-c))
    return cost,loss,c[:,None],l[:,None],c[:,None]+slope[:,None]*(t-center[:,None])


def main(folder):
    rng=np.random.default_rng(20261222)
    m=np.array([int(k) for k in json.loads((folder/'receipt.json').read_text())['lanes'][1:]])
    print(folder.name,m)
    train,valid=[sample(folder,s,m,rng) for s in ('development','validation')]
    p=train[2]
    models={kind:fit(m,p,kind) for kind in ('exp','inv','stretch')}
    for k,y in dict(models,raw=p).items():
        print('rate RMSE pp',k,ci(100*rmse(y,valid[2])))
        # Recalibrate only on margin zero, score the other margins.
        scaled=y[:,1:]*(valid[2][:,:1]/y[:,:1])
        print('anchor RMSE pp',k,ci(100*rmse(scaled,valid[2][:,1:])),
              'unscaled',ci(100*rmse(y[:,1:],valid[2][:,1:])))
    for j in (2,1):
        print('judge',j)
        cost,loss,c,l,line=summary(train,j,m)
        v,vl,*_=summary(valid,j,m)
        print('absolute RMSE measured p, raw, constant 4.4',
              ci(rmse((2*l-c)*valid[2],2*vl-v)),ci(rmse(2*loss-cost,2*vl-v)),ci(rmse(4.4*valid[2],2*vl-v)))
        print('using measured validation rates, cost and downside RMSE',
              ci(rmse(c*valid[2],v)),ci(rmse(l*valid[2],vl)))
        for k,y in models.items():
            pooled=rmse(c*y,v)
            print(k,'cost RMSE pooled,linear,raw,zero',ci(pooled),ci(rmse(line*y,v)),ci(rmse(cost,v)),ci(rmse(0,v)))
            print('pooled minus zero',ci(pooled-rmse(0,v)),'linear minus pooled',ci(rmse(line*y,v)-pooled))
            print('downside RMSE pooled,raw',ci(rmse(l*y,vl)),ci(rmse(loss,vl)))


if __name__=='__main__':
    for name in ('futility-d2-17-20261219','futility-d1-depth-benefit-20261219'):
        main(Path(sys.argv[1])/name)
