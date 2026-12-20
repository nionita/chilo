"""Sensitivity of +2 outcomes conditional on losing the cold cutoff at h=0."""
import csv, json, hashlib
from pathlib import Path
import numpy as np
import chess
roots=[json.loads(p.read_text()) for p in sorted(Path('records').glob('*.json'))]
ids=np.array([r['id'] for r in roots])
assert len(set(ids))==len(ids)==94
assert all(r['digest']==hashlib.sha256(Path('receipt.json').read_bytes()).hexdigest() for r in roots)
meta={r['root']['id']:r['root'] for r in map(json.loads,Path('../futility-random-propagation-100-20261217/results.jsonl').read_text().splitlines())}
base={r['root']:r['baseline'] for r in map(json.loads,Path('../futility-local-risk-100-20261217/results.jsonl').read_text().splitlines())}
rng=np.random.default_rng(20261221)
w=rng.multinomial(len(ids),np.full(len(ids),1/len(ids)),10000).astype(float)
def rate(a):
    s=a.sum(axis=-1,keepdims=True)
    return np.divide(100*a,s,out=np.full_like(a,np.nan,dtype=float),where=s>0)
def data(test=lambda p: True):
    x=np.zeros((len(ids),5,3))
    for i,r in enumerate(roots):
        for p in r['parents']:
            if p['outcomes'][0]==2 and test(p):
                x[i,p['d']-1,2-p['outcomes'][2]]+=p['n']/p['take']
    return x
x=data()
a=x.sum(0)
est=rate(a)
boot=rate((w@x.reshape(len(ids),-1)).reshape(-1,5,3))
loo=rate(a-x)
eq=np.nanmean(rate(x),axis=0)
print('weighted, equal, min and max leave-one-out, max5 share, first5 deleted')
with open('influence.csv','w') as f:
    writer=csv.writer(f)
    writer.writerow('root depth pieces legal check cp nodes weight persist substitute vanish shift_p shift_s shift_v'.split())
    for d in range(5):
        total=x[:,d].sum(1)
        order=np.argsort(-total)
        print(d+1, *(z[d].round(2) for z in [est,eq,loo.min(0),loo.max(0)]),round(100*total[order[:5]].sum()/total.sum(),1),rate(x[order[5:],d].sum(0)).round(2))
        for i in order:
            key=ids[i]; b=chess.Board(meta[key]['fen'])
            row=[key,d+1,len(b.piece_map()),b.legal_moves.count(),b.is_check(),base[key]['score'],base[key]['nodes'],total[i],*x[i,d],*(loo[i,d]-est[d])]
            writer.writerow(row)
        for k in [1,2]:
            i=np.argmax(abs(loo[:,d,k]-est[d,k]))
            print(ids[i],(loo[i,d]-est[d]).round(2))
with open('paired.csv','w') as f:
    writer=csv.writer(f);writer.writerow('a b measure delta low high loo_min loo_max'.split())
    pairs=[(i,j) for i in range(5) for j in range(i+1,5)]
    for i,j in pairs:
        delta=boot[:,i]-boot[:,j]
        bounds=np.percentile(delta,[2.5,97.5],axis=0)
        diff=loo[:,i]-loo[:,j]
        for k,name in enumerate(['persist','substitute','vanish']):
            writer.writerow([i+1,j+1,name,est[i,k]-est[j,k],*bounds[:,k],diff[:,k].min(),diff[:,k].max()])
        print(i+1,j+1,(est[i]-est[j]).round(1),bounds[0].round(1),bounds[1].round(1))
for phase in ('opening','middlegame','endgame'):
    sel=np.char.startswith(ids,phase)
    print(phase,sel.sum(),rate(x[sel].sum(0)).round(1).tolist())
for label,test in [('warm',lambda p:p['warm']==2),('gap<100',lambda p:p['gap']<100),('gap>=100',lambda p:p['gap']>=100),('moves>=20',lambda p:p['moves']>=20)]:
    z=data(test).sum(0)
    print(label,z.sum(1).round(),rate(z).round(1).tolist())
for label,sub in [('all',x),('original eligible',data(lambda p:p['warm']==2)),('original no cutoff',data(lambda p:p['warm']==0)),('original retained',data(lambda p:p['warm']==1))]:
    z=sub.sum(axis=0)
    print(label,'weighted counts',z.round(2).tolist())
    print('substitute among resolved',np.round(np.divide(100*z[:,1],z[:,1]+z[:,2],out=np.full(5,np.nan),where=z[:,1]+z[:,2]>0),1))
for phase in ('opening','middlegame','endgame'):
    sel=np.char.startswith(ids,phase)
    sub=x[sel,4]
    print(phase,'D5',sub.sum(axis=0),np.count_nonzero(sub[:,2]))
