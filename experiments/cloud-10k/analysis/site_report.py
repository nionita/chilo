"""Offline paired analysis of D3 internal evaluation gates."""
from pathlib import Path
import json
import sys
import zlib
import chess.engine
import numpy as np
from pipeline import verified, require, encode, sha
from model import bootstrap, bounds

CONTRACT = '0d0277eb63a0d2cb29cd2ae631d7ae0bf112f1fe00dc2da2098d33ff2a034d77'
NAMES = ['all','near','far']


def read(path,key):
    r = json.loads(zlib.decompress(path.read_bytes()))
    digest = r.pop('checksum')
    require(sha(encode(r))==digest and r['key']==key,path)
    return r


def cuts(lane,gate):
    if not lane['counts']:
        return np.zeros((65,3))
    key,num = np.array(lane['counts']).T
    # Low bits: cut, check, move index, piece band, gap, absolute eval, sign.
    active = key%2
    near = (key//120)%6<3
    it = key//184320
    require(np.all(active==((gate==0)|((gate==1)==near))) and np.all(num>0),'gate')
    return np.column_stack([np.bincount(it,weights=num*v,minlength=65)
                            for v in (near,~near,active)])


def values(moves,scores,ply):
    def u(m):
        q = scores[m]
        require(q['nodes']>0 and (q['cp'] is None)!=(q['mate'] is None),m)
        if q['cp'] is None:
            return 100.*(q['mate']>0)
        return 100*chess.engine.Cp(q['cp']).wdl(model='sf16',ply=ply).expectation()
    return [0 if m==moves[0] else u(moves[0])-u(m) for m in moves[1:]]


def collect(folder):
    contract = verified(folder/'contract.json',CONTRACT)
    for name,digest in json.loads(contract)['files'].items():
        verified(folder/name,digest)
    rows = []
    deep = []
    short = []
    ids = set()
    for order,line in enumerate((folder/'queue.jsonl').read_bytes().splitlines()):
        j = json.loads(line)
        i = j['index']
        require(i not in ids,i)
        ids.add(i)
        r = read(folder/'records'/f'{i:04d}.z',sha(contract+line))
        lanes = r['lanes']
        require(lanes[0]['trace']==j['trace'],i)
        path = folder/'deep'/f'{i:04d}.z'
        six = None
        if path.exists():
            six = read(path,sha(encode(r)))['scores']
            deep.append(order)
        board = chess.Board(j['root']['fen'])
        hist = [cuts(q,g) for g,q in enumerate(lanes)]
        for endpoint,h in enumerate((min(j['depths']),max(j['depths']))):
            if any(len(q['trace'])<h for q in lanes):
                short.append((endpoint,i))
                continue
            t = [j['ref'][h-1]]+[q['trace'][h-1] for q in lanes]
            moves = [v[1] for v in t]
            scores = values(moves,j['scores']|r['scores'],board.ply())
            deeper = values(moves,six,board.ply()) if six is not None else [np.nan]*3
            root = j['root']
            rows.append((endpoint,i,root['split'],root['phase'],h,len(board.piece_map()),
                         [v[0] for v in t],moves,scores,deeper,
                         [a[h] for a in hist],[a[:h].sum(0) for a in hist]))
    print('verified',len(ids),'deep',len(deep),'prefix',deep==list(range(len(deep))),'short',short)
    require(len(ids)==9996 and len(deep)==len(list((folder/'deep').glob('*.z'))),'coverage')
    return tuple(map(np.array,zip(*rows)))


def compare(d,moves,nodes,strata,seed):
    pairs = [(0,1),(0,2),(0,3),(3,1),(2,1)]
    loss = np.column_stack([d[:,i-1]-(d[:,b-1] if b else 0) for b,i in pairs])
    p = np.column_stack([moves[:,i]!=moves[:,b] for b,i in pairs])
    cost = np.column_stack([nodes[:,b]-nodes[:,i] for b,i in pairs])
    draws = bootstrap(np.column_stack([loss,abs(loss),p,cost,nodes[:,0]]),strata,4000,seed)
    D,A,P,C = np.split(draws[:,:20],4,axis=1)
    B = D/A
    for j,key in enumerate(NAMES+['add near','add far']):
        print(key,'P%,A,D,B,saved%',round(100*P[0,j],3),round(A[0,j]/P[0,j],3),
              bounds(D[:,j]),bounds(B[:,j]),bounds(100*C[:,j]/draws[:,20]))
    print('near-far D B',bounds(D[:,1]-D[:,2]),bounds(B[:,1]-B[:,2]))
    print('interaction',bounds(D[:,0]-D[:,1]-D[:,2]))
    return D,B


def report(data):
    endpoint,i,split,phase,h,n,nodes,moves,d,six,last,prior = data
    strata = np.char.add(phase,split)
    for k in (1,0):
        use = endpoint==k
        print('target',k,use.sum(),'mean depth',h[use].mean(),'nodes',nodes[use].mean(0))
        for label,a in [('final',last),('prior',prior)]:
            print(label,'near,far,cut',a[use].sum(0).astype(int))
        compare(d[use],moves[use],nodes[use],strata[use],20261225)
        for group in ('dev','val'):
            m = use&(split==group)
            print(group,m.sum(),'D B',d[m].mean(0).round(5),(d[m].sum(0)/abs(d[m]).sum(0)).round(4))
        if k:
            m = use&np.isfinite(six[:,0])
            print('matched sample',m.sum())
            a,b = compare(d[m],moves[m],nodes[m],strata[m],20261226)
            print('six')
            c,e = compare(six[m],moves[m],nodes[m],strata[m],20261226)
            for j,key in enumerate(NAMES):
                print(key,'6M minus 1M D B',bounds(c[:,j]-a[:,j]),bounds(e[:,j]-b[:,j]))


def load_panel(folder):
    with np.load(folder/'site-panel.npz') as z:
        return [z[f'arr_{i}'] for i in range(12)]


def overlap(folder):
    old = folder.parent/'fp-judge6m-20261222'
    queue = verified(old/'queue.json','8824cd76ba3d134143889af0145b2ab8a884d2b97f38070a9fef693efebe5cd6')
    jobs = {j['index']:j for j in json.loads(queue)}
    contract = sha((old/'runner/SHA256SUMS').read_bytes())
    total = shared = different = 0
    for path in (folder/'deep').glob('*.z'):
        i = int(path.stem)
        for u,q in json.loads(zlib.decompress(path.read_bytes()))['scores'].items():
            total += 1
            if i not in jobs or u not in jobs[i]['moves']:
                continue
            r = json.loads((old/'records'/f'{i:04d}-{u}.json').read_bytes())
            check = r.pop('checksum')
            require(sha(encode(r))==check and r['key']==sha(encode([contract,jobs[i],u,6000000])),i)
            shared += 1
            different += any(q[k]!=r['score'][k] for k in ('cp','mate','depth','nodes'))
    print('6M labels, shared, differing',total,shared,different)


def sensitivity(data):
    endpoint,i,split,phase,h,n,nodes,moves,d,six,last,prior = data
    strata = np.char.add(phase,split)
    for k in (1,0):
        use = endpoint==k
        m = use&np.isfinite(six[:,0])
        rest = use&~m
        print('sensitivity target',k,'prefix',m.sum(),'rest 1M D',d[rest].mean(0))
        for label,mask in [('dev',m&(split=='dev')),('val',m&(split=='val')),('both',m)]:
            v = six[mask]
            gap = v[:,1]-v[:,2]
            order = np.argsort(-abs(gap))
            print(label,len(v),'6M D B',v.mean(0).round(5),(v.sum(0)/abs(v).sum(0)).round(4),
                  'gap after dropping top 10',round(gap[order[10:]].mean(),5),
                  'positive negative',sum(gap>0),sum(gap<0))
        a = bootstrap(np.column_stack([d[m],six[m],abs(d[m]),abs(six[m])]),strata[m],4000,20261227)
        r = bootstrap(np.column_stack([d[rest],abs(d[rest])]),strata[rest],4000,20261228)
        a1,a6,v1,v6 = np.split(a,4,axis=1)
        w = rest.sum()/use.sum()
        # Difference estimator under random inclusion in the deeper sample.
        adjust = a6+w*(r[:,:3]-a1)
        mass = v6+w*(r[:,3:]-v1)
        def gap(x):
            return x[:,1]-x[:,2]
        print('6M gap',bounds(gap(a6)),'paired gap shift',bounds(gap(a6-a1)),
              '1M prefix-rest gap',bounds(gap(a1)-gap(r)))
        for j,key in enumerate(NAMES):
            change = six[m,j]-d[m,j]
            kept = np.argsort(-abs(change))[10:]
            print('shift',key,'trim10',round(change[kept].mean(),5),'up/down',
                  sum(change>1e-8),sum(change< -1e-8))
            print('adjusted',key,bounds(adjust[:,j]),bounds(adjust[:,j]/mass[:,j]))
        print('adjusted gap D B',bounds(gap(adjust)),bounds(gap(adjust/mass)))
        validate_models(data,use,d[:,0])


def validate_models(data,use,y):
    _,i,split,_,h,n,_,moves,_,_,last,prior = data
    # Honest feature comparison on held-out roots. Descriptive only:
    # features include the realized cut distribution of each search.
    dev = use&(split=='dev')
    val = use&(split=='val')
    def feature(a):
        denom = a[:,0,:2].sum(1)
        return np.divide(a[:,0,0],denom,out=np.zeros(len(a)),where=denom>0)
    base = np.column_stack([np.ones(len(i)),n-16,h-9])
    changed = moves[:,0]!=moves[:,1]
    severity = np.linalg.lstsq(base[dev&changed,:2],abs(y[dev&changed]),rcond=None)[0]
    magnitude = changed[val]*np.clip(base[val,:2]@severity,0,100)
    print('ALL validation, conditional D RMSE, mean predicted D, weighted sign RMSE')
    for label,basis in [('zero',base[:,:0]),('constant',base[:,:1]),('n h',base),
                        ('n h final prior',np.column_stack([base,feature(last),feature(prior)]))]:
        weight = np.sqrt(abs(y[dev]))
        beta = np.linalg.lstsq(basis[dev]*weight[:,None],np.sign(y[dev])*weight,rcond=None)[0]
        sign = np.clip(basis[val]@beta,-1,1)
        pred = sign*magnitude
        score = np.average((sign-np.sign(y[val]))**2,weights=abs(y[val]))
        print(label,round(np.sqrt(np.mean((pred-y[val])**2)),5),round(pred.mean(),5),round(np.sqrt(score),5))


if __name__=='__main__':
    folder = Path(sys.argv[1])
    data = collect(folder)
    if np.isfinite(data[9]).all():
        from site_confirm import confirm
        confirm(folder,data)
        sys.exit(0)
    require(np.isfinite(data[9][:,0]).sum()==5792,'use frozen prefix for interim report')
    np.savez(folder/'site-panel.npz',*data)
    report(load_panel(folder))
    overlap(folder)
    sensitivity(load_panel(folder))
