"""Root NNUE as a predictor of conditional D3 disagreement severity."""
import json
from pathlib import Path
import subprocess
import sys
import chess
import numpy as np
from component_data import ANCHORS
from component_fit import NEW
from component_pairs import sources
from model import bootstrap, bounds
from pipeline import package, verified, sha, require, encode

BINARY = '1c5c68b5693ecc68fa720669c618fbffaffb38370dad43480d4cf6098b995df5'


def features(folder,z):
    if 'contract' in z:
        cfg = json.loads(str(z['contract']))
        path = folder/'traces.jsonl'
        rows = [json.loads(line) for line in verified(path,cfg['traces']).splitlines()]
        require(all(r['net']==cfg['net'] for r in rows),'net')
        fens = [r['fen'] for r in rows]
        scores = [r['root_eval'] for r in rows]
    else:
        pkg = folder.parent/'cloud-packages/chilo-fp-10k-20261221'
        cfg,rows = package(pkg)
        obj = folder.parent/'fp1-250-sprt-20261219/obj1/release-avx2'
        for name,digest in cfg['objects'].items():
            verified(obj/name,digest)
        net = pkg/'weights.bin'
        verified(net,cfg['inputs']['weights.bin'])
        exe = folder/'eval_fen'
        verified(exe,BINARY)
        fens = [r['fen'] for r in rows]
        scores = []
        for j in range(0,len(rows),256):
            output = subprocess.check_output([exe,'--weights',net,*fens[j:j+256]],text=True)
            scores.extend(map(int,output.splitlines()))
    require(np.array_equal(z['ids'],[r['id'] for r in rows]) and len(scores)==len(rows),'root join')
    print('ordered evaluations SHA256',sha(json.dumps(scores).encode()))
    early = np.empty((len(rows),8))
    grid = folder.parent/'fp-margin-grid-20261221'
    different = 0
    for i,(rid,lanes,_) in enumerate(sources(folder,z)):
        require(rid==rows[i]['id'],i)
        if 'contract' in z:
            extra = rows[i]['shallow'][1:]
        else:
            rec = json.loads((grid/'records'/f'{i:04d}.json').read_bytes())
            checksum = rec.pop('checksum')
            require(sha(encode(rec))==checksum and rec['id']==rid,rid)
            extra = rec['lanes']
        ordered = sorted({q['lane']:q for q in lanes[1:]+extra}.values(),key=lambda q:q['lane'])
        require([q['lane'] for q in ordered]==[0,50,100,174,300,450,600,750],rid)
        early[i] = [q['trace'][2][2] for q in ordered]
        score = lanes[0]['trace'][2][2]
        different += int(any(early[i]!=score))

    require(i+1==len(rows),'depth 3')
    print('roots with differing depth-3 scores',different)
    return (np.array([len(chess.Board(f).piece_map()) for f in fens]),
            np.array(scores,float),np.array(early,float))


def design(name,n,e,h,early):
    cols = [np.ones(len(n))]
    if 'n' in name:
        cols.append(n-16.)
    if 'h' in name:
        cols.append(h-9.)
    if 'e' in name:
        cols.append(np.log1p(abs(e)/100.))
    if 'q' in name:
        cols.append(1/(1+(e/300.)**2))
    if 'r' in name:
        cols.append(1/(1+(early/300.)**2))
    return np.column_stack(cols)


def predict(name,beta,n,e,h,early):
    return np.clip(design(name,n,e,h,early)@beta,0,100)


def report(folder):
    z = np.load(folder/'panel.npz')
    x = z['x']
    n,e,early = features(folder,z)
    dev,val = [(z['split']==s)&~z['flags'] for s in ('dev','val')]
    p,d = x[...,1],x[...,2]
    h = x[...,0]+x[...,6]
    print('absolute eval percentiles',np.percentile(abs(e[dev]),[10,25,50,75,90,95]))
    def events(mask,rows,cols):
        i,j,k = np.where((p[:,:rows,cols]==1)&mask[:,None,None])
        k = cols[k]
        return i,j,k,h[i,j,k],d[i,j,k]
    i,j,k,dep,target = events(dev,12,ANCHORS)
    require(np.nanmin(h[p==1])>3,'score must precede disagreement')
    models = {}
    imbalance = {}
    for name in ('constant','n','nh','e','ne','nhe','nq','nhq','nr','nhr'):
        spec = '' if name=='constant' else name
        beta = np.linalg.lstsq(design(spec,n[i],e[i],dep,early[i,k]),target,rcond=None)[0]
        models[name] = spec,beta
        basis = design(spec,n[i],e[i],dep,early[i,k])
        w = np.sqrt(target)
        imbalance[name] = np.linalg.lstsq(basis*w[:,None],np.sign(x[i,j,k,4])*w,rcond=None)[0]
        print(name,beta.round(5))
    for label,rows,cols in [('anchors',12,ANCHORS),('omitted',6,NEW)]:
        i,j,k,dep,target = events(val,rows,cols)
        print(label,'events, roots',len(i),len(set(i)))
        for lo,hi in [(0,100),(100,300),(300,600),(600,np.inf)]:
            use = (abs(e[i])>=lo)&(abs(e[i])<hi)
            if not use.any() or not target[use].sum():
                continue
            print(lo,'events, A, B, severe%',use.sum(),round(target[use].mean(),3),
                  round(x[i[use],j[use],k[use],4].sum()/target[use].sum(),3),
                  round(100*np.mean(target[use]>=25),2))
        group = (np.digitize(n[i],[13,21])*rows+j)*8+k
        counts = np.bincount(group)
        totals = [np.bincount(i,minlength=len(n))]
        def cell_error(forecast):
            sums = np.bincount(j*8+k,weights=forecast-x[i,j,k,4],minlength=rows*8)
            return np.sqrt(np.mean(sums.reshape(rows,8)[:,cols]**2))/val.sum()
        print(label,'D zero',cell_error(np.zeros(len(i))))
        for name,(spec,beta) in models.items():
            pred = predict(spec,beta,n[i],e[i],dep,early[i,k])
            err = pred-target
            b = np.clip(design(spec,n[i],e[i],dep,early[i,k])@imbalance[name],-1,1)
            print(label,name,'D forecast RMSE',round(cell_error(pred*b),6))
            total = np.bincount(group,weights=err)
            cell = total[counts>0]/counts[counts>0]
            print(label,name,'event RMSE, band-cell RMSE',round(np.sqrt(np.mean(err**2)),5),
                  round(np.sqrt(np.mean(cell**2)),5))
            totals.append(np.bincount(i,weights=err**2,minlength=len(n)))
        draws = bootstrap(np.column_stack(totals)[val],z['phase'][val],4000,20261224)
        rmse = np.sqrt(draws[:,1:]/draws[:,:1])
        for a,b in [('ne','n'),('nhe','nh'),('nhe','ne'),('nhq','nh'),('nq','n'),('nr','n'),('nhr','nh')]:
            print('delta',a,b,bounds(rmse[:,list(models).index(a)]-rmse[:,list(models).index(b)]))


if __name__=='__main__':
    report(Path(sys.argv[1]).resolve())
