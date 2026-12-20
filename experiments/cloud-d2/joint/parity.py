from utility_data import rows,at,budgets
import json
from collections import Counter
counts=Counter()
for f,root,r,t in rows():
    p='../futility-d2-17-20261219/%s/%05d.json'%(root['split'],root['index'])
    fixed=json.load(open(p))['fixed']
    for b in budgets:
        for k in ('300',):
            d,n,u,s=fixed[str(b)][k]
            z=r['traces'][k]
            h=at(z,b)
            if d<=10:
                assert int(h)==d and z[h]==[n,u,s],(f,b,k,d,n,u,s,h,z[h])
                counts['exact']+=1
            else:
                assert h=='10'
                counts['censored']+=1
print(counts)
