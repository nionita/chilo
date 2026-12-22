"""Diagnose signed imbalance at achieved D3 depths on the common anchors."""
from pathlib import Path
import sys
import numpy as np
from model import bootstrap, bounds
from component_data import ANCHORS
from component_fit import fit_shape, M, NEW


def report(folder):
    z = np.load(folder/'panel.npz')
    panel = z["x"]
    x = panel[:,:,:,4]
    x = x[:,:,ANCHORS]
    a = panel[:,:,:,0]+panel[:,:,:,6]
    depth = a[:,:,ANCHORS]
    dev,val = [panel[(z["split"]==s)&~z["flags"]].mean(0) for s in ("dev","val")]
    anchor = dev[:,ANCHORS].sum((0,1))
    gain_rate,A = anchor[3]/anchor[0],anchor[2]/anchor[1]
    draws = []
    for split in ('dev','val'):
        keep = (z['split']==split)&~z['flags']
        d,h = x[keep],depth[keep]
        print(split,len(d))
        def totals(v):
            return v.sum((1,2))
        def pair(v):
            return [totals(v),totals(abs(v))]
        mass = totals(abs(d))
        order = np.argsort(-mass)
        print('active roots, top10/50 mass',sum(mass>0),mass[order[:10]].sum()/mass.sum(),
              mass[order[:50]].sum()/mass.sum())
        cols = dict(raw=pair(d),sign=pair(np.sign(d)),cap5=pair(np.clip(d,-5,5)),
                    cap10=pair(np.clip(d,-10,10)),cap25=pair(np.clip(d,-25,25)))
        for k in (10,50):
            v = d.copy()
            v[order[:k]] = 0
            cols['drop'+str(k)] = pair(v)
        for label,mask in [('early',h<=6),('middle',(h>=7)&(h<=9)),('late',h>=10)]:
            cols[label] = pair(d*mask)
        for m in ['opening','middlegame','endgame']:
            cols[m] = pair(d*(z['phase'][keep]==m)[:,None,None])
        y = np.stack(list(cols.values()),axis=2).transpose(1,2,0)
        b = bootstrap(y,z['phase'][keep],4000,20261223+len(draws))
        ratios = b[:,:,0]/b[:,:,1]
        draws.append(ratios)
        if split=="dev":
            H,P = [np.array([fit_shape(M[ANCHORS],r[ANCHORS,j],kind,True)[0] for r in dev])
                   for j,kind in enumerate(("inverse","sqrt"))]
            for label,idx in [("anchor",ANCHORS),("omitted",NEW)]:
                n = 12 if label=="anchor" else 6
                for name,B in zip(["zero"]+list(cols)[:5],[0]+list(ratios[0,:5])):
                    pred = P[:n,idx]*A*B
                    print(label,name,"D N RMSE",*[round(np.sqrt(np.mean(err**2)),5) for err in
                          (pred-val[:n,idx,4],H[:n,idx]*gain_rate-pred-val[:n,idx,5])])
        for i,name in enumerate(cols):
            print(name,bounds(ratios[:,i]),'mass',round(b[0,i,1]/b[0,0,1],4))
        for v in (d,-d):
            print('positive/negative count mean',sum((v>0).ravel()),v[v>0].mean())
    print('dev minus val')
    for i,name in enumerate(cols):
        print(name,bounds(draws[0][:,i]-draws[1][:,i]))


if __name__=='__main__':
    report(Path(sys.argv[1]))
