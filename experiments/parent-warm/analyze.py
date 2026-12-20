"""Warm unmasked vs masked decision, with matched-root cold contrasts."""
import csv, hashlib, json, sys
from pathlib import Path
import numpy as np

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def analyze(label, rows, out, contrasts):
    n=len(rows)
    print(label,n,'roots',sum(len(r['parents']) for r in rows),'parents')
    rng=np.random.default_rng(20261222)
    weights=rng.multinomial(n,[1/n]*n,5000).astype(float)
    hist={}
    def add(key,i,w,value):
        if key not in hist:
            hist[key]=np.zeros((n,4))
        hist[key][i]+=[w,w*value,1,value]
    for i,r in enumerate(rows):
        cells={(d,h,c):[pop,k,0] for d,h,c,pop,k in r['population']}
        for p in r['parents']:
            d=p['d']
            hi=int(p['gap']>=[250,51,174,501,752][d-1])
            cell=cells[d,hi,int(p['warm']==2)]
            cell[2]+=1
            assert cell[:2]==[p['n'],p['take']] and p['kinds'][0]==p['warm']
            w=p['n']/p['take']
            for field in (['outcomes','cold'] if label=='bridge' else ['outcomes']):
                z=p[field]
                for group in ['all','high' if hi else 'low',r['id'].split('-')[0]]:
                    def record(metric,value):
                        add((field,group,d,metric),i,w,value)
                    record('loss',z[0]==2)
                    record('created',z[0]==3)
                    record('warm_eligible',p['warm']==2)
                    if p['warm']==2:
                        record('lost_given_eligible',z[0]==2)
                    if z[0]==2:
                        record('both',z[1:]==[2,2])
                        for h in (1,2):
                            for k,key in enumerate(['vanish','substitute','persist','reverse']):
                                record(key+str(h),z[h]==k)
        assert all(min(pop,12)==k==actual for pop,k,actual in cells.values())
    estimates={}
    for key,a in sorted(hist.items()):
        field,group,d,m=key
        den,num,total,events=a.sum(axis=0)
        if group=='all' and m=='loss':
            assert np.isclose(den,sum(v[3] for r in rows for v in r['population'] if v[0]==d))
        b=weights@a[:,:2]
        boot=np.divide(100*b[:,1],b[:,0],out=np.full(len(b),np.nan),where=b[:,0]>0)
        point=100*num/den
        ci=np.nanpercentile(boot,[2.5,97.5]) if 0<events<total else ['','']
        out.writerow([label,*key,int(total),int(events),np.count_nonzero(a[:,0]),den,num,point,*ci])
        if group=='all':
            estimates[field,d,m]=np.r_[point,boot]
    for d in range(1,6):
        def val(k):
            return round(estimates['outcomes',d,k][0],3) if ('outcomes',d,k) in estimates else None
        print(d,*map(val,['loss','created','persist2','substitute2','vanish2','reverse2']))
        for metric in ['loss','vanish2','substitute2','persist2']:
            pairs=[('outcomes',j) for j in range(d+1,6)]
            if label=='bridge':pairs.append(('cold',d))
            for field,j in pairs:
                if ('outcomes',d,metric) in estimates and (field,j,metric) in estimates:
                    diff=estimates['outcomes',d,metric]-estimates[field,j,metric]
                    contrasts.writerow([label,metric,d,field,j,diff[0],*np.nanpercentile(diff[1:],[2.5,97.5])])

preview='--preview' in sys.argv
prefix='preview-' if preview else ''
digest=sha('receipt.json')
records=[json.loads(f.read_text()) for f in sorted(Path('records').glob('*.json'))]
assert all(r['digest']==digest for r in records)
assert len(records)==len({r['id'] for r in records})
with open(prefix+'summary.csv','w') as stream,open(prefix+'paired.csv','w') as diff:
    out=csv.writer(stream)
    contrasts=csv.writer(diff)
    out.writerow('sample context group depth metric total events roots weighted_total weighted_events percent low high'.split())
    contrasts.writerow('sample metric warm_depth minus_context minus_depth difference low high'.split())
    for name,count in [('bridge',94),('expansion',300)]:
        rows=[r for r in records if r['sample']==name]
        assert preview or len(rows)==count
        if rows:analyze(name,rows,out,contrasts)
