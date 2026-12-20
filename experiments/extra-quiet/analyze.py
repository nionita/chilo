"""Run from the completed extra-quiet directory."""
from pathlib import Path
import json
import numpy as np
import chess.engine

def points(s, ply):
    if s['cp'] is None:
        return float(s['mate'] > 0)
    return chess.engine.Cp(s['cp']).wdl(model='sf16', ply=ply).expectation()

roots = {r['id']: r for r in json.load(open('roots.json'))['roots']}
rows = [json.loads(p.read_text()) for p in sorted(Path('validation').glob('*.json'))]
assert len(rows) == len(set(r['id'] for r in rows)) == 450
for r in rows:
    assert all(v['fixed'][1] == 500000 for v in r['lanes'].values())
    assert roots[r['id']]['ply'] == r['ply']

for mode in ('fixed', 'depth10'):
    sample = [r for r in rows if all(v[mode] for v in r['lanes'].values())]
    rng = np.random.default_rng(20261220)
    weights = np.zeros((10000, len(sample)), dtype=float)
    for phase in ('opening', 'middlegame', 'endgame'):
        idx = [i for i,r in enumerate(sample) if roots[r['id']]['phase'] == phase]
        weights[:,idx] = rng.multinomial(len(idx), np.full(len(idx), 1/len(idx)), 10000)
    def report(label, x, y=None):
        y = np.ones(len(sample)) if y is None else y
        print(label, round(x.sum()/y.sum(),4), np.percentile((weights@x)/(weights@y), [2.5,97.5]).round(4))
    for a,b in [('1+','1-250'),('2+','2-450'),('2+','2-300')]:
        values = []
        for r in sample:
            x,y = [r['lanes'][k][mode] for k in (a,b)]
            u,v = (x[2],y[2]) if mode=='fixed' else (x[1],y[1])
            gaps = [0.,0.]
            if u!=v:
                gaps = [100*(points(m,r['ply'])-points(n,r['ply'])) for m,n in zip(r['scores'][u],r['scores'][v])]
            values.append([x[0],y[0],u!=v,*gaps])
        x,y,changed,low,g = np.array(values).T
        print(mode,len(sample),a,b,'changes, gains, losses',int(changed.sum()),sum(g>0),sum(g<0))
        print('means',x.mean(),y.mean())
        if mode=='fixed':
            report('depth',x-y)
        else:
            report('cost %',100*(x-y),y)
            print('median cost %',100*np.median(x/y-1))
        report('200k pp',low)
        report('1M pp',g)
        report('downside squared',np.minimum(g,0)**2)
        print('mean downside, upside',np.minimum(g,0).mean(),np.maximum(g,0).mean())
        order=np.argsort(-abs(g))
        print('largest',[(sample[i]['id'],float(g[i].round(2))) for i in order[:3]])
        print('leave one out range', (g.sum()-g.max())/(len(g)-1),(g.sum()-g.min())/(len(g)-1))

# Exploratory split by completed depth at the fixed budget.
for a,b in [('1+','1-250'),('2+','2-450'),('2+','2-300')]:
    parts = {k: [] for k in (-1,0,1)}
    for r in rows:
        x,y = [r['lanes'][k]['fixed'] for k in (a,b)]
        u,v = x[2],y[2]
        gap = 0 if u==v else 100*(points(r['scores'][u][1],r['ply'])-points(r['scores'][v][1],r['ply']))
        parts[np.sign(x[0]-y[0])].append([int(u!=v),gap])
    for k,z in parts.items():
        print(a,b,k,len(z),np.sum(z,axis=0))
