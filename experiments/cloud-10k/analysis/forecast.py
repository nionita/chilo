"""Freeze development-only extrapolations before opening 1.28M utility labels."""
from pathlib import Path
import sys
import json
import numpy as np
from model import metrics, predict
from pipeline import jobs, load, GRID, CAPS

folder = Path(sys.argv[1])
x = []
for i,j in enumerate(jobs(folder)):
    if j['split']=='dev' and not j['limits'] and not j['ties']:
        v = metrics(j,load(folder/f'{i:04d}.json',j),1)
        if np.isfinite(v[...,2]).all():
            x.append(v)
assert len(x)==5998
means = np.mean(x,axis=0)[None]
def at(y,b):
    return (y[-1]+(y[-1]-y[0])*np.log(1280000/b[-1])/np.log(b[-1]/b[0])).tolist()
out = {}
for family in ('exp','inv','linear'):
    for trend in (False,True):
        n,a = predict(means,family,trend)
        out[family+('_log' if trend else '_constant')] = [at(n[0],GRID),at(a[0],CAPS)]
print(json.dumps(out,indent=2))
