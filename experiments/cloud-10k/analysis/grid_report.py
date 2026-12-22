"""Reproduce the 320k D3 margin comparisons and leave-margin-out predictions."""
import json
from pathlib import Path
import sys
import chess.engine
import numpy as np
import adjacent
from pipeline import encode, jobs, load, require, sha, verified, GRID
from model import bootstrap, bounds

M = np.array([0,50,100,174,300,450,600,750])


def collect(folder, observe=None):
    old = folder.parent/'fp-10k-analysis-20261221'
    adj = folder.parent/'fp-adjacent-20261221'
    receipt = json.loads((folder/'receipt').read_bytes())
    entries = json.loads(verified(adj/'manifest.json',receipt['adjacent']))
    lines = verified(folder/'inputs.jsonl',receipt['inputs']).splitlines()
    contract = sha((folder/'runner/SHA256SUMS').read_bytes())
    result = []
    for i,(job,e,line) in enumerate(zip(jobs(old),entries,lines,strict=True)):
        name = f'{i:04d}.json'
        row = json.loads(line)
        x = json.loads((folder/'records'/name).read_bytes())
        check = x.pop('checksum')
        require(sha(encode(x))==check and x['key']==sha(contract.encode()+line)
                and job['id']==x['id']==e['id'] and not x['short'],i)
        prior = load(old/name,job)
        require(sha(encode(prior))==e['source'],i)
        scores = prior['scores']
        if e['moves']:
            scores.update(adjacent.read(adj/name,sha(encode(e)),e['moves']))
        require(sorted(scores)==row['known'] and not scores.keys() & x['scores'].keys(),i)
        scores.update(x['scores'])
        def point(q):
            if q['cp'] is None:
                return 100.*(q['mate']>0)
            return 100*chess.engine.Cp(q['cp']).wdl(model='sf16',ply=job['ply']).expectation()
        values = {u:[point(q) for q in pair] for u,pair in scores.items()}
        def diff(u,v,j=1):
            return 0. if u==v else values[u][j]-values[v][j]
        off = row['lanes'][0]
        lanes = sorted(row['lanes'][1:]+x['lanes'],key=lambda q:q['lane'])
        require([q['lane'] for q in lanes]==M.tolist(),i)
        ref = x['ref']
        common = min(len(q['trace']) for q in [off]+lanes)
        fixed = np.full((9,8,3),np.nan)
        metrics = []
        full = []
        for k,q in enumerate(lanes):
            for d in range(4,min(common,12)+1):
                u,v = ref[d-1][1],q['trace'][d-1][1]
                fixed[d-4,k] = [u!=v,abs(diff(u,v)),diff(u,v)]
            caps = []
            for cap in GRID:
                def trace(z):
                    return z['trace'] if cap==320000 else [t for t in z['trace'] if t[0]<cap]
                a,b = trace(off),trace(q)
                u,v,z = a[-1][1],ref[len(b)-1][1],b[-1][1]
                g,c,n = diff(v,u),diff(v,z),diff(z,u)
                require(abs(g-c-n)<1e-8,i)
                caps.append([len(b)-len(a),v!=z,abs(c),g,c,n])
            full.append(caps)
            p,r = q['decision'][1],off['decision'][1]
            metrics.append(caps[-1]+[diff(p,r),diff(p,r,0),caps[3][-1]]+
                           np.mean(caps,axis=0).tolist())
        if observe is not None:
            observe(i,job,off,lanes,full)
        result.append((job['split'],job['phase'],metrics,fixed))
    return list(map(np.array,zip(*result)))


def curve(y,family,use):
    if family=='linear':
        a = np.column_stack([np.ones(len(M)),M])
        return np.maximum(a@np.linalg.lstsq(a[use],y[use],rcond=None)[0],0)
    t = M/np.geomspace(10,10000,151)[:,None]
    basis = {'inverse':lambda:1/(1+t),'exp':lambda:np.exp(-t),
             'stretched':lambda:np.vstack([np.exp(-t**p) for p in np.linspace(.25,1,31)])}[family]()
    b = basis[:,use]
    pred = basis*((b@y[use])/(b*b).sum(1))[:,None]
    return pred[((pred[:,use]-y[use])**2).sum(1).argmin()]


def fit(dev,val):
    for family in ['linear','inverse','exp','stretched']:
        preds = []
        for k in range(len(M)):
            use = np.arange(len(M))!=k
            h,p = [curve(dev[:,j],family,use)[k] for j in (0,1)]
            g,d = [dev[use,j].sum()/dev[use,l].sum() for j,l in [(3,0),(4,1)]]
            preds.append([h,p,g*h-d*p])
        print(family,'RMSE H P N dev/val',*[np.sqrt(np.mean((preds-y[:,[0,1,5]])**2,axis=0)).round(5)
                                                for y in (dev,val)])
    print('zero N RMSE',np.sqrt(np.mean(val[:,5]**2)))


def main(folder):
    split,phase,x,fixed = collect(folder)
    means = []
    for i,s in enumerate(['dev','val','all']):
        use = split==s if s!='all' else np.ones(len(x),bool)
        y = x[use]
        mean = y.mean(0)
        means.append(mean)
        draws = bootstrap(y[:,:,:9],phase[use],4000,20261222+i)
        print(s,'H P A B G D N actualCI weakActual N200 Ngrid')
        for k,m in enumerate(M):
            h,p,a,g,d,n,actual,weak,n200 = mean[k,:9]
            print(m,np.round([h,p,a/p,d/a,g,d,n],4),bounds(draws[:,k,6]),round(weak,4),
                  round(n200,4),round(mean[k,-1],4))
        for k in range(1,len(M)):
            print('actual minus 0',M[k],bounds(draws[:,k,6]-draws[:,0,6]))
        severity = draws[:,:,2]/draws[:,:,1]
        print('A750-A0',bounds(severity[:,-1]-severity[:,0]))
        if s=='all':
            for j in range(9):
                f = fixed[:,j]
                f = f[np.isfinite(f[:,0,0])]
                p,a,d = f.mean(0).T
                print('depth',j+4,len(f),'P',p.round(4),'A',(a/p).round(3),'D',d.round(4))
    for col,family in [(0,'inverse'),(1,'stretched')]:
        y = curve(means[0][:,col],family,np.ones(8,bool))
        power = 1 if col==0 else np.log(np.log(y[2]/y[0])/np.log(y[1]/y[0]))/np.log(2)
        scale = 50/(y[0]/y[1]-1) if col==0 else 50/(-np.log(y[1]/y[0]))**(1/power)
        print(family,'amplitude scale power',y[0],scale,power)
    common = fixed[np.isfinite(fixed[:,4,0,0]),2:5]
    print('common depth 6-8',len(common))
    for k in (0,1,7):
        print(M[k],common[:,:,k,0].mean(0))
    for ix in [slice(0,6),slice(9,15)]:
        fit(means[0][:,ix],means[1][:,ix])


if __name__=='__main__':
    main(Path(sys.argv[1]))
