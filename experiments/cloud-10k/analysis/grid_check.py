"""Score frozen forecasts. Use all direct results, common coverage for attribution."""
from pathlib import Path
import json
import sys
import chess.engine
import numpy as np
from grid_return import M, CAPS, traces
from grid_finish import QUEUE, result
from model import bootstrap, bounds
from pipeline import verified, require

FORECAST = 'eabafb3d217cd4dd8353e7e3d1ea25980b9adcad55072396bf2272bbe6c0e0f0'
CONTRACT = '3a9745b8257e74499481700f065d96aba11d87ddd46e3b807d12fe3983dceaf4'


def collect(folder,stage):
    verified(folder/'contract',CONTRACT)
    require(stage in (0,1,2),'stage')
    rows = []
    for line in verified(folder/'queue',QUEUE).splitlines():
        job = json.loads(line)
        root = job['root']
        ply = chess.Board(root['fen']).ply()
        scores = job['scores']
        ref = job['ref']
        if stage:
            r = result(folder,line,1)
            scores.update(r['scores'])
        if stage==2:
            later = result(folder,line,2)
            scores.update(later['scores'])
            ref = later['ref']
        def u(m):
            q = scores[m]
            return (100*chess.engine.Cp(q['cp']).wdl(model='sf16',ply=ply).expectation()
                    if q['cp'] is not None else 100.*(q['mate']>0))
        def delta(a,b):
            return 0. if a==b else u(a)-u(b)
        lanes = job['lanes']
        actual = [[delta(m,t[0]) for m in t[1:]] for t in job['actual']] if stage else []
        measurements = []
        for b in CAPS:
            off,*on = traces(lanes,b)
            cells = []
            for t in on:
                p = g = loss = net = np.nan
                if len(t)<=len(ref):
                    a,z = ref[len(t)-1][1],t[-1][1]
                    p = float(a!=z)
                    if stage==2:
                        g = delta(a,off[-1][1])
                        loss = delta(a,z)
                        net = delta(z,off[-1][1])
                        require(abs(g-loss-net)<1e-8,job['id'])
                cells.append([len(t)-len(off),p,g,loss,net])
            measurements.append(cells)
        rows.append((root['split'],root['phase'],any(q['depth_limit'] for q in lanes),
                     actual,measurements))
    return tuple(map(np.array,zip(*rows)))


def report(data,stage):
    split,phase,limit,actual,x = data
    f = json.loads(verified(Path(__file__).with_name('predictions-1280k.json'),FORECAST))
    new = [M.index(m) for m in f['margins']]
    complete = ~limit & np.isfinite(x[:,-1,:,1]).all(1)
    print('coverage',len(x),'ceiling',limit.sum(),'common',complete.sum())
    print('H 6 caps',x[~limit,...,0].mean(0).round(5))
    def paired(samples,groups,models):
        draws = bootstrap(samples,groups,4000,20261225)
        errors = {name:np.sqrt(np.mean((draws-p)**2,axis=1)) for name,p in models.items()}
        for name,rmse in errors.items():
            print(name,'RMSE',round(rmse[0],6),'difference vs transfer',bounds(rmse-errors['transfer']))
    def score(y,models):
        for name,p in models.items():
            print(name,'RMSE',round(np.sqrt(np.mean((y-p)**2)),6))
    v = (split=='val')&~limit
    a = x[v,-1][:,new,0].mean(0)
    print('H validation',v.sum(),a.round(5))
    paired(x[v,-1][:,new,0],phase[v],dict(transfer=f['inverse']['transfer'],refit=f['inverse']['refit'],trend=f['trends']['inverse']))
    v = (split=='val')&complete
    a = x[v,-1][:,new,1].mean(0)
    print('P validation',v.sum(),a.round(5))
    paired(x[v,-1][:,new,1],phase[v],dict(transfer=f['stretch']['transfer'],refit=f['stretch']['refit'],
                 sqrt=f['P_sqrt'],trend=f['trends']['sqrt']))
    if not stage:
        return
    strata = np.char.add(phase,split)
    for name in ('dev','val','all'):
        mask = split==name if name!='all' else np.ones(len(x),bool)
        y = bootstrap(actual[mask],strata[mask],4000,20261223)
        diff = y[:,:,1]-y[:,:,0]
        print(name,'50-zero 320/1280/change',bounds(diff[:,0]),bounds(diff[:,1]),bounds(diff[:,1]-diff[:,0]))
        if name=='all':
            for j,m in enumerate(M):
                print(m,'actual vs off/zero',bounds(y[:,1,j]),bounds(y[:,1,j]-y[:,1,0]))
    val = split=='val'
    print('actual validation gains',actual[val,1][:,new].mean(0).round(5))
    models = {k:f[k] for k in ('gain_V','gain_k','gain_k_B0')}
    models['zero'] = np.zeros(5)
    score(actual[val,1][:,new].mean(0),models)
    if stage!=2:
        return
    print('N validation')
    score(x[v,-1][:,new,4].mean(0),models)
    for cap,a in zip(CAPS,x[complete].mean(0)):
        print(cap,'B',np.round(a[:,3]/abs(x[complete,CAPS.index(cap),:,3]).mean(0),4))
    a = x[complete,-1]
    require(np.isfinite(a).all(),'missing completed labels')
    draws = bootstrap(np.stack([a[:,:,3],abs(a[:,:,3])],axis=2),strata[complete],4000,20261224)
    B = draws[:,:,0]/draws[:,:,1]
    for j,m in enumerate(M):
        print(m,'H P A G D N B B-zero',a[:,j,:2].mean(0).round(5),
              round(abs(a[:,j,3]).sum()/a[:,j,1].sum(),5),
              a[:,j,2:].mean(0).round(5),bounds(B[:,j]),bounds(B[:,j]-B[:,0]))
    print('B 600-750 mean minus 0-100 mean',bounds(B[:,6:].mean(1)-B[:,:3].mean(1)))
    for name in ('dev','val'):
        loss = x[complete&(split==name),-1,:,3]
        print(name,'B',(loss.sum(0)/abs(loss).sum(0)).round(5))


if __name__=='__main__':
    report(collect(Path(sys.argv[1]),int(sys.argv[2])),int(sys.argv[2]))
