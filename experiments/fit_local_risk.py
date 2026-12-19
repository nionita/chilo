"""Fit visit-level alpha-raise probability curves and score on unseen roots."""
import csv
import math
from pathlib import Path
import sys

import numpy as np


def models(x):
    scale = np.geomspace(2, 4000, 161)
    z = x / scale[:, None]
    gauss = np.vectorize(math.erfc)(z / np.sqrt(2))
    yield 'gaussian', scale, [1.], gauss[None]
    yield 'exp', scale, [1.], np.exp(-z)[None]
    # Two-sided Student t tail, two degrees of freedom.
    yield 't2', scale, [2.], (1-z/np.sqrt(2+z*z))[None]
    for name in ['lomax', 'stretched']:
        powers = np.geomspace(.4, 64, 65) if name == 'lomax' else np.arange(10, 81)/40
        f = (1+z)**(-powers[:, None, None]) if name == 'lomax' else np.exp(-z**powers[:, None, None])
        yield name, scale, powers, f


def run(folder):
    archive = np.load(folder/'counts.npz')
    ids = archive['roots']
    n, y = [archive[k][:, :, :1000].astype(float) for k in ('visits', 'raises')]
    assert n.shape == y.shape == (94, 5, 1000) and np.all(y <= n)
    folds = np.full(len(ids), -1, int)
    rng = np.random.default_rng(20261220)
    for phase in ('opening', 'middlegame', 'endgame'):
        i = rng.permutation(np.flatnonzero(np.char.startswith(ids, phase)))
        folds[i] = np.arange(len(i)) % 5
    assert np.all((folds >= 0) & (folds < 5))
    # Last row refits all roots for descriptive coefficients only.
    mask = np.array([folds != f for f in range(6)], float)
    train_n, train_y = [np.einsum('fr,rdx->fdx', mask, a) for a in (n,y)]
    totals = train_y.sum(-1)[:, :, None, None]
    scores, params, predicted = [], [], []
    for name, scales, powers, basis in models(np.arange(1000, dtype=float)):
        logbasis = np.log(np.maximum(basis, 1e-300))
        def product(a, b):
            return (a.reshape(-1, 1000) @ b.reshape(-1, 1000).T).reshape(6,5,len(powers),-1)
        # Profile amplitude in a rare-event Poisson likelihood with visits as exposure.
        exposure = product(train_n, basis)
        amp = np.minimum(.999999, totals/exposure)
        ll = product(train_y, logbasis) + totals*np.log(amp) - exposure*amp
        for grouping in (['free','shared','split'] if len(powers)>1 else ['free']):
            prob = np.zeros_like(n)
            for fold in range(6):
                best = ll[fold].max(axis=-1)
                shape = best.argmax(axis=-1)
                if grouping == 'shared':
                    shape[:] = best.sum(axis=0).argmax()
                if grouping == 'split':
                    shape[1:] = best[1:].sum(axis=0).argmax()
                for d, j in enumerate(shape):
                    k = ll[fold,d,j].argmax()
                    a = amp[fold,d,j,k]
                    p = np.maximum(1e-300, a*basis[j,k])
                    if fold < 5:
                        prob[folds == fold,d] = p
                    else:
                        params.append([name,grouping,d+1,a,scales[k],powers[j]])
            assert np.all((prob>0)&(prob<1))
            # Exact Bernoulli test log loss. Pointwise differences are paired by root.
            loss = -(y*np.log(prob)+(n-y)*np.log1p(-prob)).sum(axis=-1)
            scores.append((name,grouping,loss))
            for d in range(5):
                for lo,hi in [(0,25),(25,100),(100,250),(250,500),(500,1000),(0,1000)]:
                    s = np.s_[:,d,lo:hi]
                    predicted.append([name,grouping,d+1,lo,hi-1,int(n[s].sum()),int(y[s].sum()),(n[s]*prob[s]).sum()])
    reference = next(loss for name,g,loss in scores if name == 'exp')
    weights = rng.multinomial(len(ids),np.full(len(ids),1/len(ids)),5000)
    results = []
    for name,g,loss in scores:
        diff = reference-loss
        delta = np.column_stack([diff,diff.sum(axis=1)])
        ci = np.percentile(weights@delta,[2.5,97.5],axis=0)
        print(name,g,delta.sum(axis=0).round(1))
        for d in range(6):
            results.append([name,g,d+1 if d<5 else 'all',delta[:,d].sum(),*ci[:,d]])
    comparisons = []
    top = next(loss for name,g,loss in scores if (name,g) == ('lomax','free'))
    for name,g,loss in scores:
        diff = (loss-top).sum(axis=1)
        comparisons.append([name,g,diff.sum(),*np.percentile(weights@diff,[2.5,97.5])])
    cut = archive['visits'][:,0,250:].sum(axis=1)
    missed = archive['raises'][:,0,250:].sum(axis=1)
    print("D1 at 250", missed.sum(), cut.sum(), (missed>0).sum(), 100*missed.sum()/cut.sum(),
          np.percentile(100*(weights@missed)/(weights@cut), [2.5,97.5]))
    print("Fitted visits and raises", n.sum(), y.sum())
    for stem,header,rows in [
        ('comparisons','family grouping nats_saved_by_free_lomax low95 high95',comparisons),
        ('parameters','family grouping depth amplitude scale power',params),
        ('oof','family grouping depth low high visits observed predicted',predicted),
        ('scores','family grouping depth nats_saved_vs_exp low95 high95',results),
        ('folds','root fold',zip(ids,folds))]:
        with (folder/(stem+'.csv')).open('w') as stream:
            w = csv.writer(stream)
            w.writerow(header.split())
            w.writerows(rows)


if __name__ == '__main__':
    run(Path(sys.argv[1]))
