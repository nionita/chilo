"""Diagnostic influence checks for two-ply outcomes, weighted within each root."""
import csv,json,hashlib
from pathlib import Path
import numpy as np
allrows=[json.loads(p.read_text()) for p in sorted(Path('records').glob('*.json'))]
assert len(allrows)==394 and all(r['digest']==hashlib.sha256(Path('receipt.json').read_bytes()).hexdigest() for r in allrows)
with open('influence.csv','w') as stream:
    writer=csv.writer(stream)
    writer.writerow('sample depth event weighted equal_root min_leave_one max_leave_one max_shift_root remove_top5'.split())
    for name in ['bridge','expansion']:
        rows=[r for r in allrows if r['sample']==name]
        x=np.zeros((len(rows),5,4))
        for i,r in enumerate(rows):
            for p in r['parents']:
                if p['outcomes'][0]==2:
                    x[i,p['d']-1,p['outcomes'][2]]+=p['n']/p['take']
        for d in range(5):
            a=x[:,d]
            def pct(v):
                return 100*v/v.sum(-1,keepdims=True)
            point=pct(a.sum(0))
            equal=pct(a[a.sum(1)>0]).mean(0)
            loo=pct(a.sum(0)-a)
            top5=pct(a[np.argsort(-a.sum(axis=1))[5:]].sum(0))
            for k,metric in enumerate(['vanish','substitute','persist','reverse']):
                key=rows[np.argmax(abs(loo[:,k]-point[k]))]['id']
                writer.writerow([name,d+1,metric,point[k],equal[k],loo[:,k].min(),loo[:,k].max(),key,top5[k]])
