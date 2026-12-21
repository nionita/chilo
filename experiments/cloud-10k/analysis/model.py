"""Whole-root uncertainty and development-only fitting of incremental utility."""
import argparse
from pathlib import Path

import chess.engine
import numpy as np

from pipeline import CAPS, GRID, LANES, jobs, load, require

M = np.array(LANES[1:])
DIRECT = [GRID.index(b) for b in CAPS]
FIELDS = 'H P G D N I actual'.split()


def metrics(job, data, judge):
    def value(u):
        q = data['scores'][u][judge]
        if q['cp'] is None:
            return 100.*(q['mate']>0)
        return 100*chess.engine.Cp(q['cp']).wdl(model='sf16', ply=job['ply']).expectation()

    def diff(a,b):
        return 0. if a == b else value(a)-value(b)

    rows = []
    for _,_,d,a,pa,h,z,pz in job['pairs']:
        n = diff(z,a)
        p = g = damage = np.nan
        if h <= len(data['ref']):
            v = data['ref'][h-1][1]
            p,g,damage = float(v!=z),diff(v,a),diff(v,z)
            require(abs(g-damage-n)<1e-8, job['id'])
        actual = diff(pz,pa) if pa else np.nan
        rows.append([h-d,p,g,damage,n,actual-n,actual])
    return np.array(rows).reshape(len(GRID),3,len(FIELDS))


def bootstrap(x, phases, reps, seed=20261221):
    # Reuse the same multiplicities for every cell and metric.
    rng = np.random.default_rng(seed)
    out = [x.mean(0)]
    groups = [x[phases==p].reshape((phases==p).sum(),-1) for p in np.unique(phases)]
    for start in range(0,reps,100):
        size = min(100,reps-start)
        draws = sum(rng.multinomial(len(y),np.full(len(y),1/len(y)),size)@y for y in groups)
        out.extend((draws/len(x)).reshape(size,*x.shape[1:]))
    return np.array(out)


def curve(y, family):
    # One scale per bootstrap fit shared across budgets. Amplitude varies with budget.
    if family == 'linear':
        design = np.array([np.ones(3),M]).T
        return np.maximum(y @ (design @ np.linalg.pinv(design)),0)
    t = M/np.geomspace(10,10000,121)[:,None]
    basis = np.exp(-t) if family=='exp' else 1/(1+t)
    basis /= np.linalg.norm(basis,axis=1)[:,None]
    dots = np.maximum(y@basis.T,0)
    best = (dots**2).sum(1).argmax(1)
    return dots[np.arange(len(y)),:,best][:,:,None]*basis[best,None,:]


def predict(x, family, trend, grid=GRID, caps=CAPS):
    # x axes are resample, budget, margin, metric.
    h,p,g,d = [x[...,i] for i in range(4)]
    def coefficient(y,z):
        den = (z*z).sum(2)
        return np.divide((y*z).sum(2),den,out=np.zeros_like(den),where=den>0)[:,:,None]
    raw = curve(h,family)*coefficient(g,h)-curve(p,family)*coefficient(d,p)
    def smooth(y,b):
        design = np.ones((len(b),1))
        if trend:
            design = np.column_stack([design,np.log(np.array(b)/200000)])
        return (design@np.linalg.pinv(design))@y
    n = smooth(raw,grid)
    if not caps:
        return n,None
    effect = smooth(x[...,5][:,DIRECT],CAPS)
    return n,n[:,DIRECT]+effect


def bounds(x):
    return np.round([x[0],*np.percentile(x[1:],[2.5,97.5])],5)


def compare(dev,val):
    for family in ['linear','exp','inv']:
        constant = {}
        for trend in [False,True]:
            n,actual = predict(dev,family,trend)
            for name,budgets,pred,obs in [('completed',GRID,n,val[...,4]),
                                          ('actual',CAPS,actual,val[...,6][:,DIRECT])]:
                err = pred-obs
                rmse = np.sqrt(np.mean(err**2,axis=(1,2)))
                print(family,'log' if trend else 'constant',name,'held-out RMSE MAE',
                      round(rmse[0],5),round(np.mean(abs(err[0])),5),
                      'zero forecast RMSE',round(np.sqrt(np.mean(obs[0]**2)),5))
                if trend:
                    print('log minus constant RMSE',bounds(rmse-constant[name]))
                else:
                    constant[name] = rmse
                for b,y in zip(budgets,pred.transpose(1,0,2)):
                    best = np.column_stack([np.zeros(len(y)),y]).argmax(1)
                    print(b,'prediction',y[0].round(5),'pick',LANES[best[0]],
                          'frequencies',np.round(np.bincount(best[1:],minlength=4)/(len(y)-1),3))


EXPECTED = {'dev':6000,'val':4000}


def report(folder, reps):
    groups = {'dev':[], 'val':[]}
    for i,job in enumerate(jobs(folder)):
        data = load(folder/f'{i:04d}.json',job)
        groups[job['split']].append((job['phase'],bool(job['limits']),bool(job['ties']),
                                     metrics(job,data,1),metrics(job,data,0)))
    fits = []
    for split,rows in groups.items():
        phase,limits,ties,x,weak = map(np.array,zip(*rows))
        require(len(x)==EXPECTED[split],split)
        valid = np.isfinite(x[...,2]).all((1,2))
        keep = valid & ~limits & ~ties
        print(split,len(x),'limits',limits.sum(),'ties',ties.sum(),'incomplete',sum(~valid),'fit',sum(keep))
        require(keep.any(),'empty attribution sample')
        seed = 20261221 + int(split=='val')
        direct = bootstrap(x[..., [4,5,6]], phase,reps,seed)
        fit = bootstrap(x[keep],phase[keep],reps,seed)
        fits.append(fit)
        for label,arr in [('all',direct),('fit',fit[..., [4,5,6]])]:
            print(label,'D3 zero actual 200k',bounds(arr[:,3,0,2]),
                  '320k minus 125k',bounds(arr[:,5,0,2]-arr[:,1,0,2]))
        print('200k judge actual D3 zero 200k',weak[:,3,0,6].mean())
        for p in np.unique(phase):
            print(p,'actual 200k',x[phase==p,3,:,6].mean(0))
        for j,b in enumerate(GRID):
            for k,m in enumerate(M):
                for f,name in enumerate(FIELDS):
                    if name in ('I','actual') and b not in CAPS:
                        continue
                    v = direct[:,j,k,f-4] if f>=4 else fit[:,j,k,f]
                    print(split,b,m,name,*bounds(v))
    compare(*fits)


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('folder',type=Path)
    cli.add_argument('--reps',type=int,default=4000)
    args = cli.parse_args()
    report(args.folder,args.reps)
