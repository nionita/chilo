"""Confirm 6M effects on the previously ungraded roots before pooling."""
import json
from pathlib import Path
import sys
import numpy as np
from model import bootstrap, bounds
from site_report import collect, overlap, require, validate_models, NAMES


def confirm(folder,data):
    endpoint,i,split,phase,h,n,nodes,moves,d,six,last,prior = data
    require(np.isfinite(six).all(),'incomplete judge')
    prefix = [json.loads(line)['index'] for line in (folder/'queue.jsonl').read_bytes().splitlines()[:2898]]
    first = np.isin(i,prefix)
    strata = np.char.add(phase,split)
    require(sum((endpoint==1)&~first)==7085 and sum((endpoint==1)&first)==2894,'split')
    for label,group in [('reserved',~first),('initial',first),('pooled',np.ones(len(i),bool))]:
        for k in (1,0):
            mask = group&(endpoint==k)
            y = d[mask]
            z = six[mask]
            print(label,k,len(y))
            draws = bootstrap(np.column_stack([y,z,abs(y),abs(z)]),strata[mask],4000,20261231+k)
            a,b,c,e = np.split(draws,4,axis=1)
            for j,name in enumerate(NAMES):
                print(name,'B1 B6 delta',round(a[0,j]/c[0,j],5),bounds(b[:,j]/e[:,j]),
                      bounds(b[:,j]/e[:,j]-a[:,j]/c[:,j]),'D6 shift',bounds(b[:,j]),bounds(b[:,j]-a[:,j]))
            print('near-far D B',bounds(b[:,1]-b[:,2]),bounds(b[:,1]/e[:,1]-b[:,2]/e[:,2]))
            shift = z[:,0]-y[:,0]
            print('D shift excluding ten largest absolute shifts',np.mean(shift[np.argsort(-abs(shift))[10:]]))
            if label=='pooled':
                u = z[:,0]
                severe = abs(u)>=25
                influence = (u-abs(u)*u.sum()/abs(u).sum())**2
                print('nonzero, severe, mass share, influence share, B SD',
                      sum(u!=0),sum(severe),abs(u[severe]).sum()/abs(u).sum(),
                      influence[severe].sum()/influence.sum(),np.std(b[1:,0]/e[1:,0],ddof=1))
                for s in ('dev','val'):
                    u = six[mask&(split==s)]
                    print(s,'B',(u.sum(0)/abs(u).sum(0)).round(5))
                validate_models(data,mask,six[:,0])
    # Match the two depth targets on the same roots.
    keys = [np.where((endpoint==k)&np.isin(i,i[endpoint==1]))[0] for k in (0,1)]
    require(np.array_equal(i[keys[0]],i[keys[1]]),'alignment')
    y = np.column_stack([six[key,0] for key in keys])
    a,b = np.split(bootstrap(np.column_stack([y,abs(y)]),strata[keys[0]],4000,20261231),2,axis=1)
    print('paired high-low B',bounds(a[:,1]/b[:,1]-a[:,0]/b[:,0]))
    overlap(folder)
    np.savez(folder/'complete-panel.npz',*data)


if __name__=='__main__':
    folder = Path(sys.argv[1])
    confirm(folder,collect(folder))
