"""Paired alpha decisions with root cluster bootstrap."""
from pathlib import Path
import numpy as np
import hashlib,csv,sys
preview='--preview' in sys.argv
prefix='preview-' if preview else ''
paths=sorted(Path('records').glob('*.npz'))
assert paths and (preview or len(paths)==94)
digest=hashlib.sha256(Path('receipt.json').read_bytes()).hexdigest()
bands=[0,25,50,100,150,200,250,300,400,500,750,1000]
hist=[]
for p in paths:
    with np.load(p) as data:
        assert str(data['digest'])==digest
        gap=data['x'];mask=data['mask']
        index=np.searchsorted(bands,gap,side='right')-1
        hist.append(np.bincount(index*32+mask,minlength=32*len(bands)).reshape(-1,32))
h=np.stack(hist)
codes=np.arange(32)
if not preview:
    assert h.sum()==8573701 and h[:,:,1::2].sum()==18041
    assert h[:,6:,:].sum()==6036600 and h[:,6:,1::2].sum()==51
rng=np.random.default_rng(20261220)
w=rng.multinomial(len(paths),np.full(len(paths),1/len(paths)),100 if preview else 5000).astype(float)
labels=['original','fresh','plus1','plus2','plus3']
with open(prefix+'transitions.csv','w') as f,open(prefix+'intervals.csv','w') as g:
    writer=csv.writer(f);ci=csv.writer(g)
    writer.writerow('band low high from to visits both_no disappear emerge both_yes roots_with_disappear roots_with_emerge'.split())
    ci.writerow('band low high from to metric numerator denominator percent lower95 upper95'.split())
    for kind in ['interval','cumulative']:
        hh=h if kind=='interval' else h[:,::-1,:].cumsum(axis=1)[:,::-1,:]
        for j,lo in enumerate(bands):
            high=bands[j+1]-1 if kind=='interval' and j+1<len(bands) else ''
            for a,b in [(0,1),(0,2),(0,3),(0,4),(1,2),(1,3),(1,4),(2,3),(3,4)]:
                idx=2*((codes>>a)&1)+((codes>>b)&1)
                counts=hh[:,j]@np.eye(4)[idx]
                no,new,lost,both=counts.sum(axis=0).astype(int)
                n=no+new+lost+both
                key=[kind,lo,high,labels[a],labels[b]]
                writer.writerow(key+[n,no,lost,new,both,*np.count_nonzero(counts[:,[2,1]],axis=0)])
                boot=w@counts
                for metric,num,den,x,y in [
                  ('disappear_given_raise',lost,lost+both,boot[:,2],boot[:,2]+boot[:,3]),
                  ('emerge_given_fail',new,no+new,boot[:,1],boot[:,0]+boot[:,1]),
                  ('raise',new+both,n,boot[:,1]+boot[:,3],boot.sum(axis=1)),
                  ('disagreement',new+lost,n,boot[:,1]+boot[:,2],boot.sum(axis=1))]:
                    ok=y>0
                    bounds=np.percentile(100*x[ok]/y[ok],[2.5,97.5]) if 0<num<den and ok.any() else ['','']
                    ci.writerow(key+[metric,num,den,100*num/den if den else '',*bounds])
                if kind=='cumulative' and lo in (0,250) and b==4:
                    print(*key,n,'disappear',lost,'emerge',new,'persist',both)
print(len(paths),'roots',h.sum(),'visits')
