"""Paired judge sensitivity on the complete frozen disagreement population."""
from pathlib import Path
import sys
import json
import chess.engine
import numpy as np
from deep_queue import collect, M
from pipeline import encode, sha, require
from model import bounds


def analyze(folder, deep=False):
    extra = {}
    if deep:
        contract = sha((folder/'runner/SHA256SUMS').read_bytes())
        for item in json.loads((folder/'queue.json').read_bytes()):
            i = item['index']
            for u in item['moves']:
                rec = json.loads((folder/'records'/f'{i:04d}-{u}.json').read_bytes())
                digest = rec.pop('checksum')
                q = rec['score']
                require(sha(encode(rec))==digest and rec['key']==sha(encode([contract,item,u,6000000]))
                        and rec['budget']==6000000 and rec['id']==item['root']['id']
                        and rec['move']==q['pv'][0]==u and q['nodes']>0,i)
                extra[i,u] = q
        nodes = np.array([q['nodes'] for q in extra.values()])
        print('nodes',len(nodes),sum(nodes<6000000),sum(nodes<5400000),np.percentile(nodes,[0,10,50,100]))
    events, strata, pairs = [], [], []
    def observe(i,job,row,x,scores):
        strata.append(job['phase']+job['split'])
        def point(q):
            if q['cp'] is None:
                return 100*float(q['mate']>0)
            return 100*chess.engine.Cp(q['cp']).wdl(model='sf16',ply=job['ply']).expectation()
        v = {u:np.round([point(q) for q in pair],6) for u,pair in scores.items()}
        for lane in row['lanes'][1:]+x['lanes']:
            for d,(a,b) in enumerate(zip(x['ref'][3:12],lane['trace'][3:12]),4):
                if a[1]!=b[1]:
                    pairs.append((i,d,a[1],b[1]))
                    if deep:
                        for u in (a[1],b[1]):
                            if len(v[u])==2:
                                v[u] = np.append(v[u],point(extra[i,u]))
                    events.append((i,lane['lane'],d,*np.round(v[a[1]]-v[b[1]],6)))
    selected = collect(folder.parent/'fp-margin-grid-20261221',observe)
    assert encode(selected)==(folder/'queue.json').read_bytes()
    i,m,d,a,b,*later = np.array(events).T
    if deep:
        z = later[0]
        for name,y in [('200k',a),('1M',b)]:
            print(name,'vs 6M nonzero, reverse, tie both',sum(y*z!=0),sum(y*z<0),sum((y==0)&(z==0)))
        a,b = b,z
    i = i.astype(int)
    strata = np.array(strata)
    dev = np.char.endswith(strata,'dev')[i]
    groups = {'all':d>0,'dev':dev,'val':~dev,'4-6':d<=6,'7-9':(d>=7)&(d<=9),'10-12':d>=10}
    groups.update({str(k):m==k for k in M})
    groups.update({'earlyDev':(d<=6)&dev,'earlyVal':(d<=6)&~dev,
                   'lateDev':(d>=7)&dev,'lateVal':(d>=7)&~dev})
    if deep:
        ok = np.array([min(extra[k,u]['nodes'],extra[k,v]['nodes'])>=5400000 for k,_,u,v in pairs])
        groups.update({'90%':ok,'90%early':ok&(d<=6),'90%mid':ok&(d>=7)&(d<=9)})
    def aggregate(mask):
        return np.stack([np.bincount(i[mask],weights=z[mask],minlength=len(strata))
                         for z in (a,abs(a),b,abs(b))],axis=1)
    x = np.stack([aggregate(mask) for mask in groups.values()],axis=1)
    rng = np.random.default_rng(20261222)
    samples = [x.sum(0)]
    blocks = [x[strata==p].reshape(sum(strata==p),-1) for p in np.unique(strata)]
    for _ in range(40):
        y = sum(rng.multinomial(len(z),np.full(len(z),1/len(z)),100)@z for z in blocks)
        samples.extend(y.reshape(100,-1,4))
    t = np.array(samples)
    ratios = t[:,:,::2]/t[:,:,1::2]
    for k,(name,mask) in enumerate(groups.items()):
        r = ratios[:,k]
        print(name,mask.sum(),len(set(i[mask])),'conditional signed/abs',np.round(t[0,k]/mask.sum(),4),
              'B',bounds(r[:,0]),bounds(r[:,1]),'delta',bounds(r[:,1]-r[:,0]))
    print('paired change signed, absolute',*[bounds((t[:,0,k+2]-t[:,0,k])/len(i)) for k in (0,1)])
    for j,k in [('4-6','7-9'),('earlyDev','lateDev'),('earlyVal','lateVal'),('0','750')]:
        diff = ratios[:,list(groups).index(j)]-ratios[:,list(groups).index(k)]
        print(j,'minus',k,bounds(diff[:,0]),bounds(diff[:,1]))
    print('both nonzero, reverse, tie both',sum(a*b!=0),sum(a*b<0),sum((a==0)&(b==0)))
    for depth in range(4,13):
        mask = d==depth
        print('depth',depth,mask.sum(),*[round(z[mask].sum()/abs(z[mask]).sum(),4) for z in (a,b)])
        if deep:
            c = aggregate(mask)[:,2:]
            largest = np.argmax(c[:,1])
            y = c.sum(0)
            rem = y-c[largest]
            print('largest root',largest,'mass',round(c[largest,1]/y[1],4),
                  'remaining B',round(rem[0]/rem[1],4))
    unique = np.zeros(len(i),bool)
    unique[np.unique(pairs,axis=0,return_index=True)[1]] = True
    both = np.isin(i,np.intersect1d(i[d<=6],i[(d>=7)&(d<=9)]))
    for label,subset in [('all',d>0),('unique',unique),('shared',both),('zero',m==0)]:
        for mask in [subset&(d<=6),subset&(d>=7)&(d<=9)]:
            c = aggregate(mask)[:,2:]
            c = c[c[:,1]>0]
            rem = c[np.argsort(-c[:,1])[10:]].sum(0)
            print(label,mask.sum(),'6M B' if deep else '1M B',round(c[:,0].sum()/c[:,1].sum(),4),
                  'drop ten',round(rem[0]/rem[1],4))
    for j,v in enumerate((a,b)):
        print('judge',j,'harm benefit tie',sum(v>0),sum(v<0),sum(v==0))
        c = x[:,0,2*j:2*j+2]
        order = np.argsort(-c[:,1])
        loo = c.sum(0)-c
        print('loo',np.percentile(loo[:,0]/loo[:,1],[0,100]))
        for n in (10,30,100):
            rem = c[order[n:]].sum(0)
            print('drop',n,'mass',1-rem[1]/c[:,1].sum(),'B',rem[0]/rem[1])


if __name__=='__main__':
    analyze(Path(sys.argv[1]),'--deep' in sys.argv)
