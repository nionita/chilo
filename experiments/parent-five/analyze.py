"""Weighted parent decisions. Supply --preview only during collection."""
from pathlib import Path
import csv, json, sys, hashlib
import numpy as np

preview='--preview' in sys.argv
prefix='preview-' if preview else ''
digest=hashlib.sha256(Path('receipt.json').read_bytes()).hexdigest()
roots=[json.load(open(p)) for p in sorted(Path('records').glob('*.json'))]
n=len(roots)
assert n==len({r['id'] for r in roots}) and (preview or n==94)
gaps=[250,51,174,501,752]
totals={}
def add(group,d,metric,i,weight,success):
    a=totals.setdefault((group,d,metric),np.zeros((n,4)))
    a[i]+=[weight,weight*success,1,int(success)]
for i,r in enumerate(roots):
    assert r['digest']==digest
    cells={(d,h,c):[population,take,0] for d,h,c,population,take in r['population']}
    assert len(cells)==20
    assert len({p['parent'] for p in r['parents']})==len(r['parents'])
    for p in r['parents']:
        d=p['d'];gap=p['gap'];hi=gap>=gaps[d-1]
        warm=p['warm'];base=p['outcomes'][0]
        cell=cells[d,hi,warm==2]
        assert cell[:2]==[p['n'],p['take']]
        cell[2]+=1
        w=p['n']/p['take']
        groups=['all','above' if hi else 'below',f"ply{p['ply']}",f'gap{min(1000,gap//100*100)}']
        if warm==2:groups.extend(['original','original_high' if hi else 'original_low'])
        for group in groups:
            def emit(name,value):add(group,d,name,i,w,value)
            emit('warm_eligible_cut',warm==2)
            emit('warm_cold_disagree',(warm>0)!=(base>0))
            emit('loss',base==2)
            for h,z in enumerate(p['outcomes'][1:],1):
                emit(f'emerge{h}',base!=2 and z==2)
                if base==2:
                    emit(f'persist{h}',z==2)
                    emit(f'substitute{h}',z==1)
                    emit(f'vanish{h}',z==0)
            if base==2:emit('both',p['outcomes'][1:]==[2,2])
    assert all(take==count==min(pop,12) for pop,take,count in cells.values())
weights=np.random.default_rng(20261220).multinomial(n,[1/n]*n,200 if preview else 5000).astype(float)
with open(prefix+'summary.csv','w') as stream:
    writer=csv.writer(stream)
    writer.writerow('group depth metric sampled events roots roots_events weighted_den weighted_num pct low95 high95'.split())
    for key,a in sorted(totals.items()):
        den,num,nr,k=a.sum(axis=0)
        boot=weights@a[:,:2]
        ok=boot[:,0]>0
        bounds=np.percentile(100*boot[ok,1]/boot[ok,0],[2.5,97.5]) if 0<k<nr else ['','']
        writer.writerow([*key,int(nr),int(k),np.count_nonzero(a[:,0]),np.count_nonzero(a[:,1]),den,num,100*num/den,*bounds])
        if key[0]=='all' and key[2]=='loss':
            pop=sum(pop for r in roots for d,_,_,pop,_ in r['population'] if d==key[1])
            assert abs(pop-den)<1e-6
            print(key,int(nr),int(k),pop)
print('Verified',n,'roots',sum(len(r['parents']) for r in roots),'sampled parents')
