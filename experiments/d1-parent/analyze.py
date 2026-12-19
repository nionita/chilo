"""Full-window ranking diagnostic at recorded non-PV parent visits."""
from pathlib import Path
import csv,hashlib,json,sys
import numpy as np
import chess
preview='--preview' in sys.argv
prefix='preview-' if preview else ''
digest=hashlib.sha256(Path('receipt.json').read_bytes()).hexdigest()
roots=[json.load(open(p)) for p in sorted(Path('records').glob('*.json'))]
assert all(r['digest']==digest for r in roots)
print(len(roots),'roots',sum(len(r['parents']) for r in roots),'selected parents')
totals=[sum(r[k] for r in roots) for k in ['visits','population','high','original','emerging']]
print('visits,parents,high,raises,new',totals)
if not preview:
    assert len(roots)==len({r['id'] for r in roots})==94
    assert totals[0]==8573701 and totals[3:]==[51,3909]
counts={}
def add(group,depth,root,metrics):
    for name,value in metrics.items():
        key=group,depth,name
        pair=counts.setdefault(key,np.zeros((len(roots),2)))
        pair[root]+=int(value),1
moves=0
for i,r in enumerate(roots):
    for p in r['parents']:
        b=chess.Board(p['fen'])
        assert {m.uci() for m in b.legal_moves}=={m[0] for m in p['moves']},p['fen']
        moves+=len(p['moves'])
        s=np.array([v[2:] for v in p['moves']])
        skip=np.array([bool(v[1]) for v in p['moves']])
        assert skip.any() and not skip[0]
        ref=s.argmax(axis=0)
        kept=np.where(skip[:,None],-100000,s).argmax(axis=0)
        a=p['alpha']
        visited=dict(p['visited'])
        if p['gap']>=250:
            assert all(not(m&1) or idx in p['targeted'] for idx,m in visited.items())
        for h in range(4):
            scores=s[:,h]
            top=scores.max()
            best_kept=scores[kept[h]]
            shallow=scores[ref[0]]
            pruned=scores[kept[0]]
            metrics=dict(shallow_inferior=shallow<top,shallow_changed=ref[0]!=ref[h],
                shallow_pruned=skip[ref[0]],all_best_removed=best_kept<top,
                any_raise=top>a,cutoff_lost=top>a>=best_kept,
                worse=pruned<shallow,better=pruned>shallow,same=pruned==shallow,
                switched=kept[0]!=ref[0],pruned_inferior=pruned<top,
                rescue=pruned==top>shallow,spoil=shallow==top>pruned,
                costly=shallow-pruned>=25,helpful=pruned-shallow>=25)
            if p['random']:
                add('all',h,i,metrics)
                add('high' if p['gap']>=250 else 'low',h,i,metrics)
                for m in [100,150,200,300,500]:
                    if p['gap']>=m:add('gte'+str(m),h,i,metrics)
            for idx in p['targeted']:
                assert skip[idx] and p['gap']>=250
                target=scores[idx]
                add('original' if visited[idx]&1 else 'emerging',h,i,dict(
                    **metrics,target_raises=target>a,target_best=target==top,
                    target_unique=target>np.delete(scores,idx).max(),
                    target_beats_kept=target>best_kept,
                    target_only_cutoff=target>a>=best_kept,
                    alternative_raises=best_kept>a))
print(moves,'legal moves, each at 4 horizons')
w=np.random.default_rng(20261220).multinomial(len(roots),[1/len(roots)]*len(roots),100 if preview else 5000).astype(float)
with open(prefix+'summary.csv','w') as stream:
    writer=csv.writer(stream)
    writer.writerow('sample extra metric count total roots percent lo hi'.split())
    for k,x in sorted(counts.items()):
        num,den=x.sum(axis=0)
        boot=w@x
        valid=boot[:,1]>0
        bounds=np.percentile(100*boot[valid,0]/boot[valid,1],[2.5,97.5]) if 0<num<den else ['','']
        writer.writerow([*k,int(num),int(den),np.count_nonzero(x[:,1]),100*num/den,*bounds])
        if k[0] in ('high','original','emerging') and k[1]==3 and k[2] in ('target_best','all_best_removed','better','worse','target_raises','cutoff_lost','shallow_inferior'):
            print(k[0],k[2],int(num),int(den))
