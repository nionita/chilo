"""Paired deep utility, depth value and disagreement diagnostics."""
from pathlib import Path
import json
import sys
import chess.engine
import numpy as np
from deep_complete import QUEUE, read
from shallow_report import records
from model import bootstrap, bounds
from pipeline import encode, sha, verified, require, completed

CAPS = [320000,400000,500000,640000,800000,1000000,1280000]


def collect(folder, observe=None):
    base = folder.parent
    contract = sha((folder/'SHA256SUMS').read_bytes())
    lines = verified(folder/'queue',QUEUE).splitlines()
    grid = base/'fp-margin-grid-20261221'
    old = verified(grid/'inputs.jsonl',json.loads((grid/'receipt').read_bytes())['inputs'])
    rows = []
    for line,prev,(i,row,_) in zip(lines,old.splitlines(),records(base/'fp-shallow-20261222'),strict=True):
        key = sha(contract.encode()+line+encode(row))
        job = row['job'] = json.loads(line)
        data = read(folder/'records'/f'{i:04d}.json',key,row)
        require(job['index']==i and job['id']==row['root']['id'],i)
        scores = row['scores']|data['scores']
        def value(u):
            q = scores[u]
            if q['cp'] is None:
                return 100*float(q['mate']>0)
            return 100*chess.engine.Cp(q['cp']).wdl(model='sf16',ply=row['ply']).expectation()
        def delta(u,v):
            return 0. if u==v else value(u)-value(v)
        ref = [z[1] for z in data['ref']]
        lanes = job['lanes']
        table = []
        for cap in CAPS:
            group = json.loads(prev)['lanes'] if cap==320000 else lanes
            traces = [q['trace'] if cap in (320000,1280000) else completed(q['trace'],cap) for q in group]
            a = traces[0]
            moves = []
            for q,b in zip(group[1:],traces[1:]):
                u,z = a[-1][1],b[-1][1]
                n = delta(z,u)
                g = d = p = np.nan
                if len(b)<=len(ref):
                    v = ref[len(b)-1]
                    g,d,p = delta(v,u),delta(v,z),float(v!=z)
                    require(abs(g-d-n)<1e-8,i)
                actual = delta(q['decision'][1],group[0]['decision'][1]) if cap in (320000,1280000) else np.nan
                moves.append([len(b)-len(a),p,g,d,n,actual-n,actual])
            table.append(moves)
        if observe is not None:
            observe(i,job,lanes,table)
        adj = np.full(8,np.nan)
        fixed = np.full((9,3,3),np.nan)
        for j,(u,v) in enumerate(zip(ref[3:11],ref[4:12])):
            adj[j] = delta(v,u)
        for k,q in enumerate(lanes[1:]):
            for j,(u,v) in enumerate(zip(ref[3:12],q['trace'][3:12])):
                cost = delta(u,v[1])
                fixed[j,k] = [u!=v[1],cost,abs(cost)]
        rows.append((row['root']['split'],row['root']['phase'],data['short'] or
                     any(q['depth_limit'] for q in lanes),table,adj,fixed))
    return map(np.array,zip(*rows))


def report(folder):
    forecasts = json.loads(verified(folder/'forecast.json','b96e272e357872045e4a7d6fe7f93b70a8a4d8ed20e71d8d8b802b1083500905'))
    split,phase,flag,x,adj,fixed = collect(folder)
    for i,stage in enumerate(('dev','val','all')):
        mask = split==stage if stage!='all' else np.ones(len(x),bool)
        strata = np.char.add(phase,split)
        y = x[mask][:,[0,-1]]
        keep = mask & ~flag
        print(stage,len(y),keep.sum())
        direct = bootstrap(y[...,4:],strata[mask],4000,20261222+i)
        fit = bootstrap(x[keep][:,[0,-1],:,:5],strata[keep],4000,20261222+i)
        for k,m in enumerate([0,174,750]):
            a,b = direct[:,:,k,2].T
            print(m,'actual',bounds(a),bounds(b),'difference',bounds(b-a))
            print('N I',bounds(direct[:,1,k,0]),bounds(direct[:,1,k,1]))
            print('H P G D N',fit[0,:,k].round(5).tolist())
            print('delta G D',*[bounds(fit[:,1,k,j]-fit[:,0,k,j]) for j in (2,3)])
            if k:
                print('actual vs zero',bounds(b-direct[:,1,0,2]))
        if stage=='val':
            target = direct[0,1,:,[0,2]]
            for name,pred in dict(forecasts,zero=np.zeros((2,3))).items():
                print(name,'RMSE N actual',np.sqrt(np.mean((target-pred)**2,axis=1)).round(5))
        if stage!='all':
            continue
        print('completed by budget',np.mean(x[...,4],axis=0).round(4))
        for d in range(8):
            ok = np.isfinite(adj[:,d])
            print('adj',d+4,ok.sum(),bounds(bootstrap(adj[ok,d],strata[ok],4000)))
        for limit in [10,12]:
            ok = np.isfinite(adj[:,limit-5])
            z = bootstrap(adj[ok,:limit-4],strata[ok],4000)
            print('common',limit,ok.sum(),z[0].round(4),'last two minus first two',
                  bounds(z[:,-2:].mean(1)-z[:,:2].mean(1)))
        for lo,hi in [(4,6),(7,9),(10,12)]:
            v = np.nan_to_num(fixed[:,lo-4:hi-3]).sum(1)
            draws = bootstrap(v,strata,4000)
            print('B',lo,hi,[bounds(draws[:,k,1]/draws[:,k,2]) for k in range(3)])
        for j in range(9):
            ok = np.isfinite(fixed[:,j]).all(axis=(1,2))
            z = fixed[ok,j].sum(0)
            print('fixed',j+4,ok.sum(),'P D B',(z[:,0]/sum(ok)).round(4),
                  (z[:,1]/sum(ok)).round(4),np.divide(z[:,1],z[:,2],out=np.full(3,np.nan),where=z[:,2]>0).round(4))


if __name__=='__main__':
    report(Path(sys.argv[1]))
