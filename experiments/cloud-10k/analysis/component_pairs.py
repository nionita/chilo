"""Count ordered D2/D3 move pairs once or with their observed exposures."""
from pathlib import Path
import json
import sys
import numpy as np
from component_data import ANCHORS, M
from deep_complete import QUEUE
from model import bootstrap, bounds
from pipeline import verified, require, encode, sha


def sources(folder, panel):
    if 'contract' in panel:
        receipt = json.loads(str(panel['contract']))
        for line in verified(folder/'traces.jsonl',receipt['traces']).splitlines():
            row = json.loads(line)
            yield row['id'],row['deep'],row.get('extended_ref',row['ref'])
    else:
        deep = folder.parent/'fp-deep-analysis-20261222'
        for i,line in enumerate(verified(deep/'queue',QUEUE).splitlines()):
            job = json.loads(line)
            rec = json.loads((deep/'records'/f'{i:04d}.json').read_bytes())
            checksum = rec.pop('checksum')
            require(sha(encode(rec))==checksum and rec['id']==job['id'],i)
            yield job['id'],job['lanes'],[t[1] for t in rec['ref']]


def summarize(events):
    # Within one root. Retain direction when D2 and D3 exchange moves.
    groups = {'raw':[], 'unique':{}, 'depth':{}, 'margin':{}}
    for band in ('early','middle','late'):
        groups[band] = []
        groups[band+'1'] = {}
    for h,m,u,v,d in events:
        band = 'early' if h<=6 else 'middle' if h<=9 else 'late'
        groups['raw'].append(d)
        groups[band].append(d)
        for key,index in [('unique',(u,v)),('depth',(h,u,v)),('margin',(m,u,v)),(band+'1',(u,v))]:
            require(groups[key].setdefault(index,d)==d,'inconsistent label')
    result = {}
    for key,vals in groups.items():
        a = list(vals.values()) if isinstance(vals,dict) else vals
        result[key] = a
        if key in ('unique','raw'):
            result[key+'25'] = [d for d in a if abs(d)>=25]
    def counts(a):
        return [sum(d>0 for d in a),sum(d<0 for d in a),
                sum(d for d in a if d>0),-sum(d for d in a if d<0)]
    return {k:counts(v) for k,v in result.items()}


def report(folder):
    panel = np.load(folder/'panel.npz')
    x = panel['x'][:,:,ANCHORS]
    ids = panel['ids']
    flags = panel['flags']
    rows = []
    for i,(rid,lanes,ref) in enumerate(sources(folder,panel)):
        require(ids[i]==rid and [q['lane'] for q in lanes]==['off']+M[ANCHORS].tolist(),i)
        if flags[i]:
            continue
        events = []
        for j,k in zip(*np.nonzero(x[i,:,:,1])):
            h = int(x[i,j,k,0]+x[i,j,k,6])
            u,v = ref[h-1],lanes[k+1]['trace'][h-1][1]
            require(u!=v,i)
            d = float(x[i,j,k,4])
            if d:
                events.append((h,k,u,v,d))
        rows.append(summarize(events))
    require(len(rows)==sum(~flags),'coverage')
    keys = list(rows[0])
    data = np.array([list(r.values()) for r in rows],float)
    ratios = []
    for j,s in enumerate(('dev','val')):
        mask = panel['split'][~flags]==s
        a = data[mask]
        b = bootstrap(a,panel['phase'][~flags][mask],4000,20261223+j)
        plus,minus,loss,gain = b.transpose(2,0,1)
        B = (loss-gain)/(loss+gain)
        ratios.append(B)
        print(s)
        for i,k in enumerate(keys):
            print(k,a[:,i,:2].sum(0).astype(int),bounds(B[:,i]),
                  'L/G',np.round([loss[0,i]/plus[0,i],gain[0,i]/minus[0,i]],3),
                  'mass',round((loss[0,i]+gain[0,i])/(loss[0,0]+gain[0,0]),4))
        for i in [0,keys.index('unique')]:
            print(keys[i],'L-G',bounds(loss[:,i]/plus[:,i]-gain[:,i]/minus[:,i]))
        for key in ('raw','unique'):
            i,t = keys.index(key),keys.index(key+'25')
            print(key,'tail share, contribution to B, rest',
                  bounds((loss[:,t]+gain[:,t])/(loss[:,i]+gain[:,i])),
                  bounds((loss[:,t]-gain[:,t])/(loss[:,i]+gain[:,i])),
                  bounds((loss[:,i]-gain[:,i]-loss[:,t]+gain[:,t])/(loss[:,i]+gain[:,i])))
        print('raw minus unique',bounds(B[:,0]-B[:,keys.index('unique')]))
    gap = ratios[0]-ratios[1]
    for band in ('early','middle','late'):
        print(band,'gap raw and once',bounds(gap[:,keys.index(band)]),bounds(gap[:,keys.index(band+'1')]))
    print('gap raw, unique, change',bounds(gap[:,0]),bounds(gap[:,keys.index('unique')]),
          bounds(gap[:,0]-gap[:,keys.index('unique')]))


if __name__=='__main__':
    report(Path(sys.argv[1]))
