"""Build the common D3 fitting panel from one verified, net-specific trace export."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from component_data import M, ANCHORS, BUDGETS
from pipeline import completed, require


def convert(row):
    x = np.full((12,8,9),np.nan)
    fixed = np.full((9,3,3),np.nan)
    adj = np.full(8,np.nan)
    ref = row['ref']
    u = row['utility']
    def delta(a,b):
        return 0. if a==b else u[a]-u[b]
    require(all(0 <= v <= 100 for v in u.values()),'utility')
    extended = row.get('extended_ref',ref)
    require(extended[:len(ref)]==ref,'extended control')
    for j,(a,b) in enumerate(zip(ref[3:11],ref[4:12])):
        adj[j] = delta(b,a)
    for name,cols in [('shallow',range(8)),('deep',ANCHORS)]:
        lanes = row[name]
        require([q['lane'] for q in lanes]==['off']+M[list(cols)].tolist(),name)
        end = 5 if name=='shallow' else 11
        for i,q in enumerate(lanes):
            t = q['trace']
            require(t and all(a[0]<b[0] for a,b in zip(t,t[1:]))
                    and 0<t[0][0] and t[-1][0]<=BUDGETS[end],'trace')
            if not i:
                require([v[1] for v in t]==ref[:len(t)],'control')
            if end==11:
                prev = row['shallow'][0 if not i else 1+cols[i-1]]['trace']
                require(prev==completed(t,BUDGETS[5]),'prefix')
        for k,q in zip(cols,lanes[1:]):
            if end==11:
                for j,(a,b) in enumerate(zip(ref[3:12],q['trace'][3:12])):
                    c = delta(a,b[1])
                    fixed[j,list(cols).index(k)] = [a!=b[1],c,abs(c)]
            for j in range(end-5,end+1):
                a,b = [v['trace'] if j==end else completed(v['trace'],BUDGETS[j])
                       for v in (lanes[0],q)]
                require(a and b and len(b)<=len(extended),'depth coverage')
                v,z = extended[len(b)-1],b[-1][1]
                g,c = delta(v,a[-1][1]),delta(v,z)
                n = delta(z,a[-1][1])
                actual = delta(q['decision'][1],lanes[0]['decision'][1]) if j==end else np.nan
                x[j,k] = [len(b)-len(a),v!=z,abs(c),g,c,n,len(a),actual,actual-n]
    return x,adj,fixed


def build(folder):
    receipt = json.loads((folder/'contract.json').read_text())
    for key in ('net','profile','judge','roots','traces'):
        digest = receipt[key]
        require(len(digest)==64 and len(bytes.fromhex(digest))==32,key)
    path = folder/'traces.jsonl'
    ids,split,phase,rows = [],[],[],[]
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for line in f:
            digest.update(line)
            row = json.loads(line)
            require(row['net']==receipt['net'] and row['split'] in ('dev','val'),'contract')
            ids.append(row['id'])
            split.append(row['split'])
            phase.append(row['phase'])
            rows.append(convert(row))
    require(digest.hexdigest()==receipt['traces'],'export digest')
    require(len(set(ids))==len(ids) and set(split)=={'dev','val'},'sample')
    x,adj,fixed = map(np.array,zip(*rows))
    with (folder/'panel.npz').open('xb') as f:
        np.savez(f,x=x,adj=adj,fixed=fixed,ids=ids,phase=phase,split=split,
                 flags=np.zeros(len(ids),bool),contract=json.dumps(receipt,sort_keys=True))


if __name__=='__main__':
    build(Path(sys.argv[1]))
