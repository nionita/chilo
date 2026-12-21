"""Read the previous 3,200-root direct comparisons without starting engines."""
import hashlib
import json
from pathlib import Path
import sys

import chess.engine
import numpy as np

from model import predict


def main(folder):
    hashes = {}
    for name in ['inputs.sha256', 'results.sha256']:
        for line in (folder/name).read_text().splitlines():
            sha, path = line.split()
            hashes[path] = sha

    def load(path):
        data = (folder/path).read_bytes()
        if hashlib.sha256(data).hexdigest() != hashes[path]:
            raise ValueError(path)
        return json.loads(data)

    rng = np.random.default_rng(20261221)
    groups = {'development': [], 'validation': []}
    grid = (200000,500000,1000000)
    attr = {k:[] for k in groups}
    for i in range(3200):
        name = f'{i:04d}.json'
        row = load('rows/'+name)
        scores = row['scores']
        if row['missing']:
            scores.update(load('direct/'+name))

        def value(u):
            q = scores[u][1]
            if q['cp'] is None:
                return float(q['mate'] > 0)*100
            return 100*chess.engine.Cp(q['cp']).wdl(model='sf16', ply=row['ply']).expectation()

        def gain(b, lane):
            t = row['budgets'][str(b)]
            a, z = t['off'][-1][1], t[lane][-1][1]
            return value(z)-value(a) if z != a else 0.

        ref = row['budgets']['1000000']['off']
        if 'refs/'+name in hashes:
            ref = load('refs/'+name)
        scores.update(load('extended/'+name)['scores'])
        if not row['limits'] and len(ref)>=row['target']:
            def point(b,l):
                t = row['budgets'][str(b)]
                h = len(t[l])
                a,v,z = t['off'][-1][1],ref[h-1][1],t[l][-1][1]
                g = value(v)-value(a) if v!=a else 0.
                d = value(v)-value(z) if v!=z else 0.
                return [h-len(t['off']),float(v!=z),g,d,g-d]
            attr[row['split']].append([[point(b,l) for l in ('0','174','750')] for b in grid])
        groups[row['split']].append((bool(row['limits']), [[gain(b, l) for l in ('0','174','750')]
                                                          for b in grid]))
    for stage, rows in groups.items():
        x = np.array([a for _, a in rows])
        print(stage, len(x), 'budget means by margin', x.mean(0).round(5))
        delta = x[:, 2]-x[:, 0]
        keep = np.array([not flag for flag, _ in rows])
        n = len(x)
        draws = np.vstack([rng.multinomial(n, np.full(n, 1/n), 100) @ delta/n for _ in range(40)])
        print('1M minus 200k', delta.mean(0).round(5), '95% intervals',
              np.percentile(draws, [2.5,97.5], axis=0).round(5))
        print('remove limits', delta[keep].mean(0).round(5), 'changed utility counts',
              (delta != 0).sum(0), 'leave-one-out endpoints',
              ((delta.sum(0)-delta.max(0))/(n-1)).round(5),
              ((delta.sum(0)-delta.min(0))/(n-1)).round(5))


    print('fit counts', [len(v) for v in attr.values()])
    dev,val = [np.mean(v,axis=0)[None] for v in attr.values()]
    target = val[0,...,4]
    print('held-out zero forecast RMSE',np.sqrt(np.mean(target**2)).round(5))
    for f in ('linear','exp','inv'):
        for trend in (False,True):
            pred,_ = predict(dev,f,trend,grid,())
            err = pred[0]-target
            print(f,'log' if trend else 'constant','RMSE MAE',np.sqrt(np.mean(err**2)).round(5),
                  np.mean(abs(err)).round(5),'margin 0',pred[0,:,0].round(5))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
