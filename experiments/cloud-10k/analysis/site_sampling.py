"""Offline sampling diagnostics. Freeze the original prefix, never inspect later labels."""
from pathlib import Path
import sys
import numpy as np
from model import bootstrap, bounds
from site_report import load_panel
from pipeline import require


def shares(strata,size):
    # Largest remainder, maintaining phase and split proportions.
    counts = np.unique(strata,return_counts=True)[1]
    quota = counts*size/len(strata)
    take = np.floor(quota).astype(int)
    take[np.argsort(take-quota,kind='stable')[:size-take.sum()]] += 1
    return take


def resample(y,strata,size,reps,seed):
    # Collapse zero events into one category per stratum. Denominators
    # are random, so retain the original probability of sampling zeros.
    rng = np.random.default_rng(seed)
    sums = np.zeros((reps,2))
    for group,k in zip(np.unique(strata),shares(strata,size)):
        values = y[strata==group]
        nonzero = values[values!=0]
        if not len(nonzero):
            continue
        weights = np.full(len(nonzero)+1,1./len(values))
        weights[-1] = 1.-len(nonzero)/len(values)
        target = np.column_stack([nonzero,abs(nonzero)])
        for start in range(0,reps,256):
            block = sums[start:start+256]
            block += rng.multinomial(k,weights,len(block))[:,:-1]@target
    return np.divide(sums[:,0],sums[:,1],out=np.full(reps,np.nan),where=sums[:,1]>0)


def study(label,y,strata,sizes,seed):
    a = abs(y)
    b = y.sum()/a.sum()
    influence = y-b*a
    sq = influence**2
    severe = a>=25
    top = np.argsort(-a)
    print(label,'N, active, B, sign, mass-equivalent count',len(y),sum(a>0),round(b,5),
          round(np.sign(y[a>0]).mean(),5),round(a.sum()**2/(a@a),2))
    print('severe count/mass/squared influence, top 1% mass',
          sum(severe),round(a[severe].sum()/a.sum(),4),round(sq[severe].sum()/sq.sum(),4),
          round(a[top[:round(.01*len(y))]].sum()/a.sum(),4))
    print('largest leave-one-out change',round(np.max(abs(influence/(a.sum()-a))),6))
    for size in sizes:
        draws = resample(y,strata,size,10000,seed+size)
        v = draws[np.isfinite(draws)]
        sd = v.std(ddof=1)
        z = (v-v.mean())/sd
        print(size,'sd, percentiles, negative fraction, excess kurtosis, undefined',
              round(sd,5),np.percentile(v,[2.5,50,97.5]).round(5),
              round(np.mean(v<0),4),round(np.mean(z**4)-3,3),len(draws)-len(v))


def contrasts(x,strata,names):
    draws = bootstrap(np.column_stack([x,abs(x)]),strata,4000,20261229)
    num,den = np.split(draws,2,axis=1)
    ratios = num/den
    for j,key in enumerate(names):
        print(key,bounds(ratios[:,j]))
    for j in range(1,len(names)):
        print(names[j],'-',names[0],bounds(ratios[:,j]-ratios[:,0]))


def depth_check(y,h,strata):
    # Shared bootstrap weights for D, absolute mass and sign.
    early = h<10
    parts = np.column_stack([y,abs(y),y*early,abs(y)*early,np.sign(y),y!=0])
    draws = bootstrap(parts,strata,4000,20261230)
    d,a,de,ae,sign,active = draws.T
    low,high = de/ae,(d-de)/(a-ae)
    print('depth <10 vs >=10 n',early.sum(),sum(~early),'B',bounds(low),bounds(high),
          'difference',bounds(low-high))
    print('D, sign imbalance, B-sign',bounds(d),bounds(sign/active),bounds(d/a-sign/active))
    print('corr absolute mass with B',round(np.corrcoef(a[1:],(d/a)[1:])[0,1],4))


def report(folder,old):
    endpoint,i,s,p,h,n,nodes,moves,d,six,last,prior = load_panel(folder)
    strata = np.char.add(p,s)
    main = endpoint==1
    # Queue order equals panel order within target, except for short traces.
    # Restrict by IDs, even if a future report includes more completed labels.
    import json
    ids = [json.loads(line)['index'] for line in (folder/'queue.jsonl').read_bytes().splitlines()[:2898]]
    prefix = main&np.isin(i,ids)
    require(main.sum()==9979 and prefix.sum()==2894 and np.isfinite(six[prefix]).all(),'coverage')
    study('1M full',d[main,0],strata[main],[100,400,2000,5000,9979,20000,30000],131)
    study('1M prefix',d[prefix,0],strata[prefix],[2894],231)
    study('6M prefix',six[prefix,0],strata[prefix],[100,400,2000,2894,9979,20000,30000],331)
    depth_check(d[main,0],h[main],strata[main])
    depth_check(six[prefix,0],h[prefix],strata[prefix])
    contrasts(np.column_stack([d[prefix,0],six[prefix,0]]),strata[prefix],['1M','6M'])
    z = np.load(old/'panel.npz')
    x = z['x']
    for k,j in [(0,5),(1,11)]:
        m = endpoint==k
        require(np.array_equal(x[i[m],j,0,4],d[m,0]),'same D')
    # The full, earlier 1M panel needs no gate-completion condition.
    keep = ~z['flags']
    st = np.char.add(z['phase'][keep],z['split'][keep])
    for j,cap in [(5,'320k'),(11,'1280k')]:
        print(cap,'1M paired margins',sum(keep))
        contrasts(x[keep,j,:,4][:,[0,3,7]],st,['0','174','750'])
    print('1M paired caps at zero')
    contrasts(x[keep,:,:,4][:,[5,11],0],st,['320k','1280k'])


if __name__=='__main__':
    report(Path(sys.argv[1]),Path(sys.argv[2]))
