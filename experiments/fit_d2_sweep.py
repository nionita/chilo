"""Fit signed cost on development before scoring all models on the reused second sample."""
from compare_futility_models import fit, interval, samples, rmse
import json
from pathlib import Path
import numpy as np
import sys

folder=Path(sys.argv[1])
m=np.array([int(k) for k in json.loads((folder/'receipt.json').read_text())['lanes'] if k!='base'])
assert len(m)==17
grid=np.arange(1001)
for judge in (1,0):
    t=samples(folder,'development',m,judge)
    preds={}
    print('judge',judge)
    for family in ('inv','exp'):
        h,a,b=fit(t[1],m,grid,family)
        print('depth',family,a,b)
        for loss in ('signed','downside','zero'):
            if loss=='zero':
                cost,a,b=0.,0.,0.
            else:
                cost,a,b=fit(t[2 if loss=='signed' else 3],m,grid,'exp')
            u=h*t[0].mean(axis=1)[:,None]-cost
            peak=u.max(axis=1)
            opt=np.argmax(u,axis=1)
            enabled=opt[1:][peak[1:]>0]
            print(family,loss,round(a,4),round(b,1),'opt',opt[0] if peak[0]>0 else 'off',
                  'best tested',m[u[0,m].argmax()] if peak[0]>0 else 'off',
                  'max',round(peak[0],5),'off',round(np.mean(peak[1:]<=0),3),
                  'conditional 95%',np.percentile(enabled,[2.5,97.5]) if len(enabled) else None)
            preds[family,loss]=u[0,m]
    v=samples(folder,'validation',m,judge)
    for key,p in preds.items():
        print(key,'net RMSE',rmse(p,v[4])[0].round(5))
    print('m train_depth train_cost train_net prediction valid_depth valid_cost valid_net lo hi')
    for i,k in enumerate(m):
        print(k,*np.round([t[1][0,i],t[2][0,i],t[4][0,i],preds['inv','signed'][i],
                           v[1][0,i],v[2][0,i],v[4][0,i]],4),*interval(v[4][:,i]))
    for k in (0,100,150,200,300,400,500,1000):
        i,j=list(m).index(250),list(m).index(k)
        delta=v[4][:,i]-v[4][:,j]
        print('250 minus',k,delta[0].round(5),*interval(delta))
