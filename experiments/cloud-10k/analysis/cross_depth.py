"""Historical incremental-policy comparisons. Never impute ungraded disagreements."""
import json
from pathlib import Path
import sys
import chess.engine
import numpy as np
from pipeline import SF, verified, require, sha


def reader(folder, *lists):
    hashes = {}
    for fname in lists:
        for line in (folder/fname).read_text().splitlines():
            h,k = line.split(maxsplit=1)
            hashes[k] = h
    def read(name):
        return json.loads(verified(folder/name,hashes[name]))
    return read


def collect(base):
    a,b,c,j = [base/('futility-'+s) for s in ['d1-depth-benefit-20261219','d2-17-20261219',
                                               'd3-20261220','joint-20261220']]
    for p in (a,b,c,j):
        verified(p/'stockfish-16',SF)
    one = reader(a,'results-final.sha256')
    two = reader(b,'results.sha256')
    three = reader(c,'checkpoint.sha256')
    joint = reader(j,'joined.sha256','utility_scores.sha256')
    roots = json.loads((j/'roots.json').read_bytes())
    for name in ('roots.json','validation.json'):
        require(sha((a/name).read_bytes())==sha((b/name).read_bytes()),name)
    pools = {s:json.loads((a/n).read_bytes())['roots'] for s,n in
             [('development','roots.json'),('validation','validation.json')]}
    out = np.full((len(roots),3,10,4),np.nan)
    final = base/'futility-results-20261221'
    scored = reader(final,'inputs.sha256','results.sha256')
    fixed = np.zeros((len(roots),3,3,4))
    missing = []
    for i,r in enumerate(roots):
        f = f'{i:04d}.json'
        k = r['index']
        src = pools[r['split']][k]
        require(all(src[n]==r[n] for n in ('id','fen','start_fen','history')),i)
        path = f"{r['split']}/{k:05d}.json"
        p,q,t,z = one(path),two(path),three('labels/'+f),joint('joined/'+f)
        require(all(w['id']==r['id'] and w['ply']==p['ply'] for w in (p,q,t,z)),i)
        scores = p['scores']|q['scores']|t['scores']|z['scores']
        for sub in ('extra/','utility_scores/'):
            if (j/(sub+f)).exists():
                scores.update(joint(sub+f))
        def value(info):
            if info['cp'] is None:
                return 100.*(info['mate']>0)
            return 100*chess.engine.Cp(info['cp']).wdl(model='sf16',ply=p['ply']).expectation()
        data = scored('rows/'+f)
        require(data['id']==r['id'] and data['ply']==p['ply'],i)
        other = data['scores']
        if data['missing']:
            other.update(scored('direct/'+f))
        other.update(scored('extended/'+f)['scores'])
        scores.update(other)
        ref = data['budgets']['1000000']['off']
        if (final/'refs'/f).exists():
            ref = scored('refs/'+f)
        for bi,budget in enumerate(('200000','500000','1000000')):
            tr = data['budgets'][budget]['0']
            for level,(depth,move,control) in enumerate([
                    (p['fixed'][budget]['0'][0],p['fixed'][budget]['0'][2],p['ref']),
                    (q['fixed'][budget]['0'][0],q['fixed'][budget]['0'][2],q['ref']),
                    (len(tr),tr[-1][1],{str(h+1):v for h,v in enumerate(ref)})]):
                if str(depth) not in control:
                    continue
                u = control[str(depth)][1]
                fixed[i,level,bi] = [depth,move!=u]+[
                    value(scores[u][h])-value(scores[move][h]) if move!=u else 0 for h in (0,1)]
        policies = [p['ref'],q['ref'],z['traces']['300'],z['traces']['d3-0']]
        need = set()
        for d in range(1,11):
            for l,(prev,new) in enumerate(zip(policies,policies[1:])):
                if str(d) not in prev or str(d) not in new:
                    continue
                u,v = prev[str(d)][1],new[str(d)][1]
                absent = {u,v}-scores.keys() if u!=v else set()
                need.update(absent)
                out[i,l,d-1,:2] = [u!=v,len(absent)>0]
                if not absent:
                    out[i,l,d-1,2:] = [value(scores[u][h])-value(scores[v][h]) if u!=v else 0
                                       for h in (0,1)]
        if need:
            missing.append((i,sorted(need)))
    print('missing roots, moves',len(missing),sum(len(v) for i,v in missing))
    return roots,out,missing,fixed



def compare(roots,x,judge,dedup=False):
    # Score the same target cells for both alignments, leaving out one FP level.
    keep = (x[:,:,:,0]>0).all((1,2))
    dev = np.array([r['split']=='development' for r in roots])[keep]
    counts = np.zeros((keep.sum(),3,16,3))
    for l in range(3):
        for bi in range(3):
            depth,changed,weak,strong = x[keep,l,bi].T
            v = [weak,strong][judge]
            for d in range(1,16):
                mask = depth==d
                if dedup and bi:
                    mask &= ~(x[keep,l,:bi,0]==d).any(1)
                counts[mask,l,d] += np.stack([changed,v,abs(v)],axis=1)[mask]
    print('judge',judge,'complete roots',sum(keep),'cells: changes, B dev/val/pooled')
    total = counts.sum(0)
    for l in range(3):
        for d in range(6,13):
            def ratio(a):
                return round(a[1]/a[2],3) if a[2]>0 else None
            print(l+1,d,int(total[l,d,0]),*[ratio(c[l,d]) for c in
                  (counts[dev].sum(0),counts[~dev].sum(0),total)])
    # Phase and split stratification with joint resampling over all settings.
    strata = np.array([r['phase']+r['split'] for r in roots])[keep]
    rng = np.random.default_rng(20261222)
    samples = []
    for sel in (dev,~dev):
        blocks = [counts[sel&(strata==s)].reshape(sum(sel&(strata==s)),-1) for s in np.unique(strata[sel])]
        draws = [counts[sel].sum(0)]
        for _ in range(40):
            y = sum(rng.multinomial(len(z),np.full(len(z),1/len(z)),100)@z for z in blocks)
            draws.extend(y.reshape(100,-1,16,3))
        samples.append(np.array(draws))
    train,test = samples
    def B(z):
        return np.divide(z[...,1],z[...,2],out=np.full_like(z[...,1],np.nan),where=z[...,2]>0)
    def ci(a):
        return np.round([a[0],*np.nanpercentile(a[1:],[2.5,97.5])],4)
    for l in range(3):
        print('B at 7-8 and 9-10',l+1,*[ci(B((train+test)[:,l,d:d+2].sum(1))) for d in (7,9)])
    for ds in (range(8,11),range(8,10)):
        results = []
        for shift in (0,1,None):
            errors = []
            for l in range(3):
                for d in ds:
                    if shift is None:
                        pred = B(sum(train[:,k,7:12].sum(1) for k in range(3) if k!=l))
                    else:
                        pred = B(sum(train[:,k,d+shift*(k-l)] for k in range(3) if k!=l))
                    errors.append(pred-B(test[:,l,d]))
            results.append(np.sqrt(np.mean(np.square(errors),axis=0)))
        print('constant',ci(results[2]),'distance minus constant',ci(results[1]-results[2]))
        print('targets',list(ds),'RMSE depth/distance/difference',ci(results[0]),ci(results[1]),
              ci(results[1]-results[0]),'valid',np.isfinite(results[1]-results[0]).sum())


if __name__=='__main__':
    roots,x,missing,fixed = collect(Path(sys.argv[1]))
    for k in range(3):
        print('policy',k+1,'changes and missing by depth',np.nansum(x[:,k,:,:2],axis=0).astype(int).T)
    for j in (0,1):
        compare(roots,fixed,j)
    print("unique root/level/depth")
    compare(roots,fixed,1,True)
