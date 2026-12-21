"""Estimate one additional completed D2 ply from the frozen adjacent queue."""
import sys
import json
from pathlib import Path
import numpy as np
import chess.engine
from adjacent import read
from pipeline import jobs, load, require, sha, encode
from model import bootstrap, bounds


def collect(folder):
    old = folder.parent/'fp-10k-analysis-20261221'
    groups = []
    manifest = json.loads((folder/'manifest.json').read_bytes())
    for i,(job,e) in enumerate(zip(jobs(old),manifest,strict=True)):
        name = f'{i:04d}.json'
        row = load(old/name,job)
        require(sha(encode(row))==e['source'] and job['id']==e['id'],i)
        scores = row['scores']
        if e['moves']:
            scores.update(read(folder/name,sha(encode(e)),e['moves']))
        def value(u,j):
            q = scores[u][j]
            if q['cp'] is None:
                return 100.*(q['mate']>0)
            return 100*chess.engine.Cp(q['cp']).wdl(model='sf16',ply=job['ply']).expectation()
        x = np.zeros((8,5))
        moves = e['choices']
        for k,(a,b) in enumerate(zip(moves,moves[1:])):
            weak,gain = [value(b,j)-value(a,j) if a!=b else 0. for j in (0,1)]
            x[k] = [1,a!=b,weak,gain,abs(gain)]
        groups.append((job['split'],job['phase'],x))
    return list(map(np.array,zip(*groups)))


def report(x,phase,seed):
    # Reweight by covered roots in each draw, keeping all depths together.
    t = bootstrap(x,phase,4000,seed)
    gains = t[:,:,3]/t[:,:,0]
    for k,(n,m,w,g,a) in enumerate(x.sum(0)):
        v = x[x[:,k,0]>0,k,3]
        print(k+4,int(n),int(m),'P A B',np.round([m/n,a/m,g/a],4),
              'weak',round(w/n,4),'strong',bounds(gains[:,k]),
              'LOO',np.round([(g-v.max())/(n-1),(g-v.min())/(n-1)],4))
    for h in (8,10):
        keep = x[:,h-5,0]>0
        y = x[keep,:h-4,3]
        z = bootstrap(y,phase[keep],4000,seed+h)
        print('common',h,len(y),'gain',y.mean(0).round(4),'odd minus even starting depth',
              bounds(z[:,1::2].mean(1)-z[:,::2].mean(1)),
              'last two minus first two',bounds(z[:,-2:].mean(1)-z[:,:2].mean(1)))
    return gains[0]


def fit(train,test):
    d = np.arange(6)
    for name in ['constant','linear','inv','exp']:
        if name=='exp':
            basis = np.exp(-np.linspace(0,2,2001)[:,None]*d)
            preds = ((basis@train[:6])/(basis**2).sum(1))[:,None]*basis
            pred = preds[((preds-train[:6])**2).sum(1).argmin()]
        else:
            design = {'constant':np.ones((6,1)), 'linear':np.column_stack([d*0+1,d]),
                      'inv':1/(4+d[:,None])}[name]
            pred = design@np.linalg.pinv(design)@train[:6]
        print(name,pred.round(4),'validation RMSE',round(np.sqrt(((pred-test[:6])**2).mean()),5))


if __name__=='__main__':
    split,phase,x = collect(Path(sys.argv[1]))
    means = []
    for i,s in enumerate(['dev','val','all']):
        mask = split==s if s!='all' else np.ones(len(x),bool)
        print(s)
        means.append(report(x[mask],phase[mask],20261221+i))
    fit(*means[:2])
    for h in (None,10):
        train = x[split=='dev',:6]
        test = x[split=='val',:6]
        if h:
            train = train[train[:,-1,0]>0]
            test = test[test[:,-1,0]>0]
        a,b = train.sum(0),test.sum(0)
        imbalance = a[:,3].sum()/a[:,4].sum()
        forecast = imbalance*a[:,4]/a[:,0]
        print('common',h,'B',imbalance,'validation B',b[:,3].sum()/b[:,4].sum(),
              'constant B forecast',forecast.round(4),'validation RMSE',
              np.sqrt(np.mean((forecast-b[:,3]/b[:,0])**2)))
        if h:
            print('common pooled P A B')
            for n,m,_,g,v in a+b:
                print(np.round([m/n,v/m,g/v],4))
