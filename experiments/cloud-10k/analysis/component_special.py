"""D3 severe-pair sensitivity and constrained B curves on the 36 anchors."""
from pathlib import Path
import json
import sys
import chess.engine
import numpy as np
from component_pairs import sources, ANCHORS, M
from pipeline import package, verified, sha, encode, require
from model import bootstrap, bounds

QUEUE6 = '8824cd76ba3d134143889af0145b2ab8a884d2b97f38070a9fef693efebe5cd6'


def value(q,board):
    if q['cp'] is None:
        return 100.*(q['mate']>0)
    return 100*chess.engine.Cp(q['cp']).wdl(model='sf16',ply=board.ply()).expectation()


def collect(folder,z):
    pkg = folder.parent/'cloud-packages/chilo-fp-10k-20261221'
    _,roots = package(pkg)
    judge = folder.parent/'fp-judge6m-20261222'
    contract = sha((judge/'runner/SHA256SUMS').read_bytes())
    queue = {q['index']:q for q in json.loads(verified(judge/'queue.json',QUEUE6))}
    x = z['x'][:,:,ANCHORS]
    ids,flags = z['ids'],z['flags']
    counts = []
    pairs = []
    for i,(rid,lanes,ref) in enumerate(sources(folder,z)):
        root = roots[i]
        require(rid==ids[i]==root['id'],i)
        board = chess.Board(root['fen'])
        n = len(board.piece_map())
        counts.append(n)
        if flags[i]:
            continue
        seen = {}
        for j,k in zip(*np.nonzero(abs(x[i,:,:,4])>=25)):
            h = int(x[i,j,k,6]+x[i,j,k,0])
            a,b = ref[h-1],lanes[k+1]['trace'][h-1][1]
            seen.setdefault((a,b),[]).append((h,int(k),float(x[i,j,k,4])))
        for (a,b),events in seen.items():
            h,k,d = min(events)
            item = queue.get(i)
            later = None
            if item and {a,b}<=set(item['moves']):
                require(item['root']['id']==rid,i)
                scores = []
                for u in (a,b):
                    r = json.loads((judge/'records'/f'{i:04d}-{u}.json').read_bytes())
                    check = r.pop('checksum')
                    require(sha(encode(r))==check and r['key']==sha(encode([contract,item,u,6000000]))
                            and r['score']['pv'][0]==u,i)
                    scores.append(r['score'])
                later = value(scores[0],board)-value(scores[1],board)
            t = lanes[k+1]['trace']
            pairs.append(dict(i=i,id=rid,pieces=n,a=a,b=b,h=h,d=d,later=later,
                              margin=int(M[ANCHORS[k]]),hits=len(events),end=len(t),
                              converge=len(t)>h and len(t)<=len(ref) and ref[len(t)-1]==t[-1][1],
                              trace=t,off=lanes[0]['trace']))
    require(len(pairs)==343,'pair count')
    return np.array(counts),pairs


def overview(z,n,pairs):
    x = z['x'][:,:,ANCHORS]
    d = x[:,:,:,4]
    hits = (abs(d)>=25).any((1,2))
    for lo,hi in [(2,12),(13,20),(21,32),(2,32)]:
        use = (n>=lo)&(n<=hi)&~z['flags']
        p = [q for q in pairs if use[q['i']]]
        later = np.array([q['later']*np.sign(q['d']) for q in p if q['later'] is not None])
        deeper = [q for q in p if q['end']>q['h']]
        print(lo,hi,'roots/severe/pairs',sum(use),sum(hits&use),len(p),
              '6M covered/same/severe',len(later),sum(later>0),sum(later>=25),
              'chilo deeper/converge',len(deeper),sum(q['converge'] for q in deeper))
    for q in pilot_cases(pairs):
        print('pilot',q['id'],q['i'],q['a'],q['b'],q['h'],q['pieces'],q['d'],q['later'])


def pilot_cases(pairs):
    """Select by original impact only, within sign and material groups."""
    for side in (1,-1):
        for low in (True,False):
            pool = [q for q in pairs if q['d']*side>0 and (q['pieces']<=16)==low and q['later'] is not None]
            yield max(pool,key=lambda r:abs(r['d'])*r['hits'])


def fit(z,n):
    x = z['x']
    dev,val = [(z['split']==s)&~z['flags'] for s in ('dev','val')]
    h = x[...,6]+x[...,0]
    d = x[...,4]
    train = d[dev][:,:,ANCHORS]
    depth = h[dev][:,:,ANCHORS]
    # Least squares on sign(D), weighted by absolute damage.
    t = np.linspace(0,2,2001)
    levels = np.unique(depth)
    mass = np.array([abs(train[depth==j]).sum() for j in levels])
    signed = np.array([train[depth==j].sum() for j in levels])
    basis = np.exp(-t[:,None]*np.maximum(levels-4,0))
    num = basis@signed
    den = (basis*basis)@mass
    amp = np.clip(num/den,0,1)
    best = np.argmin(amp**2*den-2*amp*num)
    print('exp amplitude and decay',amp[best],t[best])
    for name,lane,cols in [('anchors',12,ANCHORS),('omitted',6,[1,2,4,5,6])]:
        target = d[val,:lane][:,:,cols].mean(0)
        severity = abs(d[dev,:lane][:,:,cols])
        depths = h[dev,:lane][:,:,cols]
        for kind,b,l in [('zero',0,0),('constant',amp[0],0),('exp',amp[best],t[best])]:
            pred = (severity*b*np.exp(-l*np.maximum(depths-4,0))).mean(0)
            print(name,kind,'D RMSE',np.sqrt(np.mean((pred-target)**2)))
    for lo,hi in [(2,12),(13,20),(21,32)]:
        use = (n>=lo)&(n<=hi)&~z['flags']
        y = d[use][:,:,ANCHORS]
        a = h[use][:,:,ANCHORS]
        print('pieces',lo,hi,'depth',a.mean())
        hits = abs(y)>=25
        strata = np.char.add(z['phase'][use],z['split'][use])
        for low,high in [(1,64),(1,6),(7,9),(10,64)]:
            band = (a>=low)&(a<=high)
            print(low,high,'exposures',band.sum(),'severe',sum(hits[band]),
                  'distinct roots with severe pair',sum((hits&band).any((1,2))))
        print('root incidence percent',bounds(100*bootstrap(hits.any((1,2)),strata,4000)))


def standardize(z,n):
    # Compare identical achieved-depth mixtures. Cluster the 36 cells by root.
    x = z['x'][:,:,ANCHORS]
    h = x[...,6]+x[...,0]
    d = x[...,4]
    levels = np.arange(7,12)
    target = np.array([(h[~z['flags']]==j).sum() for j in levels],float)
    target /= target.sum()
    print('depth mix',target)
    estimates = []
    for lo,hi in [(2,12),(13,20),(21,32)]:
        use = (n>=lo)&(n<=hi)&~z['flags']
        y = d[use]
        changed = x[use,:,:,1]
        rows = []
        for j in levels:
            mask = h[use]==j
            rows.append(np.column_stack([(mask*v).sum((1,2)) for v in
                                         (1,changed,abs(y)>=25,y,abs(y))]))
        strata = np.char.add(z['phase'][use],z['split'][use])
        b = bootstrap(np.stack(rows,axis=1),strata,4000,20261225+lo)
        r = (b[:,:,1:]/b[:,:,:1]*target[None,:,None]).sum(1)
        p,s,c,a = r.T
        estimates.append(s)
        print('A',bounds(a/p))
        print(lo,'standardized P%, severe%, severe per disagreement%, B',
              bounds(100*p),bounds(100*s),bounds(100*s/p),bounds(c/a))
        for split in ('dev','val'):
            yy = y[z['split'][use]==split]
            print(split,'B',yy.sum()/abs(yy).sum())
    print('difference high minus low pp',bounds(100*(estimates[-1]-estimates[0])))


def severity_fit(z,n):
    # Conditional on observed disagreements. Use one piece value per root.
    x = z['x']
    mask = ~z['flags']
    train = mask&(z['split']=='dev')
    test = mask&(z['split']=='val')
    p,d = [x[...,j] for j in (1,2)]
    def totals(y):
        return y[train][:,:,ANCHORS].sum((1,2))
    w = totals(p)
    design = np.column_stack([np.ones(sum(train)),n[train]-16])
    beta = np.linalg.solve(design.T@(w[:,None]*design),design.T@totals(d))
    constant = totals(d).sum()/w.sum()
    print('A constant and linear',constant,beta)
    for name,budget,cols in [('anchors',12,ANCHORS),('omitted',6,[1,2,4,5,6])]:
        for label,pred in [('constant',np.full(len(n),constant)),('linear',beta[0]+beta[1]*(n-16))]:
            residuals = []
            for lo,hi in [(2,12),(13,20),(21,32)]:
                keep = test&(n>=lo)&(n<=hi)
                changed = p[keep,:budget][:,:,cols]
                count = changed.sum(0)
                require(count.min()>0,'empty cell')
                residuals.extend(((d[keep,:budget][:,:,cols]-changed*pred[keep,None,None]).sum(0)/count).ravel())
            print(name,label,'conditional A RMSE',np.sqrt(np.mean(np.square(residuals))))


def cp_check(folder,z,n):
    # Sensitivity to WDL saturation. Omit comparisons involving mate scores.
    from shallow_report import records
    x = z['x'][:,:,ANCHORS]
    h = x[...,6]+x[...,0]
    cp = np.full(h.shape,np.nan)
    best = np.full(h.shape,np.nan)
    it = records(folder.parent/'fp-shallow-20261222')
    for (i,row,_),(rid,lanes,ref) in zip(it,sources(folder,z),strict=True):
        if z['flags'][i]:
            continue
        require(rid==row['root']['id'],i)
        deep = folder.parent/'fp-deep-analysis-20261222/records'/f'{i:04d}.json'
        scores = row['scores']|json.loads(deep.read_bytes())['scores']
        board = chess.Board(row['root']['fen'])
        for j,k in zip(*np.nonzero(x[i,:,:,1])):
            level = int(h[i,j,k])-1
            a = scores[ref[level]]
            b = scores[lanes[k+1]['trace'][level][1]]
            require(abs(value(a,board)-value(b,board)-x[i,j,k,4])<1e-8,i)
            if a['cp'] is not None and b['cp'] is not None:
                cp[i,j,k] = abs(a['cp']-b['cp'])
                best[i,j,k] = max(a["cp"],b["cp"])
    for lo,hi in [(2,12),(13,20),(21,32)]:
        use = (n>=lo)&(n<=hi)&~z['flags']
        total = np.zeros(8)
        for level in range(7,12):
            mask = h[use]==level
            y = cp[use][mask]
            better = best[use][mask]
            balanced = abs(better)<=100
            saturated = ((better-y>200)|(better< -200))
            total += ((h[~z['flags']]==level).sum()/mask.sum())*np.array([
                x[use,:,:,1][mask].sum(),np.isfinite(y).sum(),(y>=50).sum(),
                (y>=100).sum(),(y>=200).sum(),balanced.sum(),
                (balanced&(y>=100)).sum(),(saturated&(y>=100)).sum()])
        print(lo,'cp coverage, >=50/100/200 cp given finite disagreement',total[1]/total[0],total[2:5]/total[1],
              "balanced fraction, large given balanced, lopsided share of large",
              total[5]/total[1], total[6]/total[5], total[7]/total[3])


if __name__=='__main__':
    folder = Path(sys.argv[1])
    z = np.load(folder/'panel.npz')
    n,pairs = collect(folder,z)
    (folder/'special.json').write_bytes(encode(pairs))
    overview(z,n,pairs)
    fit(z,n)
    standardize(z,n)
    severity_fit(z,n)
    cp_check(folder,z,n)
