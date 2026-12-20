"""Printed rates are visit weighted. Bootstrap resamples roots and keeps paired searches together."""
import numpy as np
from pathlib import Path
import json,csv,hashlib,sys

preview='--preview' in sys.argv
prefix='preview-' if preview else ''
digest=hashlib.sha256(Path('receipt.json').read_bytes()).hexdigest()
roots=[json.loads(f.read_text()) for f in sorted(Path('records').glob('*.json'))]
assert all(r['digest']==digest for r in roots)
rng=np.random.default_rng(20261222)

def ratio(b,x):
    den=b@x[:,1]
    return np.divide(100*(b@x[:,0]),den,out=np.full(len(b),np.nan),where=den>0)

def analyze(rows,label,writer):
    n=len(rows)
    b=np.vstack([np.ones(n),rng.multinomial(n,[1/n]*n,5000)])
    hist={}
    model=[]
    for i,r in enumerate(rows):
        def add(group,d,k,num,den):
            z=hist.setdefault((group,d,k),np.zeros((n,2)))
            z[i]+=[num,den]
        for d,high,tt,nodes,cuts,first,q,qfirst in r['census']:
            for group in ['all','high' if high else 'low','tt' if tt else 'no_tt']:
                add(group,d,'first_move',first,cuts)
                add(group,d,'first_quiet',qfirst,q)
                add(group,d,'tt_present',tt*nodes,nodes)
        for p in r['parents']:
            d=p['d'];w=p['n']/p['take']
            high=p['gap']>=[250,51,174,501,752][d-1]
            k=p['kinds'];nodes=p['nodes']
            assert k[0] in (0,1,2) and k[1] in (0,1)
            if k[0] and not k[1]:
                model.append((i,d,p['gap'],p['ply'],p['tt'],p['ne'],p['first'],w,int(k[4]>0 and not k[5])))
            for group in ['all','high' if high else 'low','tt' if p['tt'] else 'no_tt']:
                for h,j in [(0,0),(2,4)]:
                    off,masked,first,random=map(bool,k[j:j+4])
                    for arm,decision in [('first',first),('random',random)]:
                        if off and not masked:
                            add(group,d,arm+'_rescue'+str(h),w*decision,w)
                        add(group,d,arm+'_loss'+str(h),w*(off and not decision),w)
                        if masked:
                            add(group,d,arm+'_break'+str(h),w*(not decision),w)
                    if off and not masked:
                        add(group,d,'rescue_diff'+str(h),w*(int(first)-int(random)),w)
                if k[0] and not k[1]:
                    add(group,d,'both_lost',w*(k[4]>0 and not k[5]),w)
                    if k[4] and not k[5]:
                        for j,arm in [(2,'first'),(3,'random')]:
                            add(group,d,arm+'_rescue_both',w*(k[j]>0 and k[j+4]>0),w)
                for j,arm in enumerate(['mask','first','random'],1):
                    add(group,d,arm+'_savings',w*(nodes[0]-nodes[j]),w*nodes[0])
    for key,x in sorted(hist.items()):
        if x[:,1].sum()==0:continue
        rates=ratio(b,x)
        writer.writerow([label,*key,*x.sum(axis=0),rates[0],*np.nanpercentile(rates[1:],[2.5,97.5])])
    print(label,n,'roots',len(model),'initial losses')
    return np.array(model,float).T

def predictors(t):
    i,d,x,p,tt,ne,first,w,y=t
    g=np.log1p(x/100)
    z=[np.ones(len(x)),d==1,d==2]
    shapes={'constant':z[:1],'inverse':[z[0],1/d],'group':z,
            'five':z+[d==3,d==4],'group_gap':z+[g],
            'interaction':z+[g,g*(d==1),g*(d==2)]}
    shapes['ply']=shapes['interaction']+[p]
    shapes['order']=shapes['ply']+[tt,np.log1p(first),np.log(ne)]
    return {k:np.column_stack(v) for k,v in shapes.items()}

def logistic(x,w,y):
    a=np.zeros(x.shape[1])
    for _ in range(50):
        p=1/(1+np.exp(-x@a))
        delta=np.linalg.solve((x.T*(p*(1-p)*w))@x,x.T@(w*(y-p)))
        a+=delta
        if abs(delta).max()<1e-9:return a
    raise ValueError('fit failed')

with open(prefix+'ordering.csv','w') as f:
    writer=csv.writer(f)
    writer.writerow('sample group depth metric numerator denominator percent lower upper'.split())
    samples=[]
    for label,count in [('bridge',94),('expansion',300)]:
        rows=[r for r in roots if r['sample']==label]
        assert preview or len(rows)==count
        if rows:samples.append(analyze(rows,label,writer))
if preview:sys.exit()
a,v=samples
test=predictors(v)
boot=np.vstack([np.ones(300),rng.multinomial(300,[1/300]*300,5000)])
losses={}
for name,x in predictors(a).items():
    coef=logistic(x,a[-2],a[-1])
    pred=1/(1+np.exp(-test[name]@coef))
    def total(z):return np.bincount(v[0].astype(int),weights=v[-2]*z,minlength=300)
    err=ratio(boot,np.column_stack([total((pred-v[-1])**2),total(1)]))/100
    losses[name]=err
    print(name,round(err[0],6),'coefficients',coef.round(5))
for a,b in [('group','constant'),('group','inverse'),('five','group'),('group_gap','group'),('interaction','group_gap'),('ply','interaction'),('order','ply')]:
    x=losses[a]-losses[b]
    print(a,b,round(x[0],6),np.percentile(x[1:],[2.5,97.5]))
