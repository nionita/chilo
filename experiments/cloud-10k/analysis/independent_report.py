"""Offline confirmation on new openings. Never treat supplemental games as independent."""
from pathlib import Path
import sys
import json
import chess.engine
import numpy as np
from pipeline import encode, require, sha, verified
from model import bootstrap, bounds

CONTRACT = '4db64327a062d66c48c2c60be9422563c69e77ee5616c22daaa2edd65082e569'


def measure(r,b):
    def value(u):
        q = r['scores'][u]
        require(q['pv'][0]==u and q['nodes']>0 and (q['cp'] is None)!=(q['mate'] is None),u)
        if q['cp'] is None:
            return 100.*(q['mate']>0)
        return 100*chess.engine.Cp(q['cp']).wdl(model='sf16',ply=b.ply()).expectation()
    def diff(a,z):
        return 0. if a==z else value(a)-value(z)
    rows = []
    for (a,z),cap in zip(r['lanes'],(320000,1280000),strict=True):
        require(a['nodes']==z['nodes']==cap and not any(a['cuts'][2:]) and not any(z['cuts'][3:]),r['id'])
        d,h = len(a['trace']),len(z['trace'])
        u,v = a['trace'][-1][1],z['trace'][-1][1]
        g = p = loss = np.nan
        net = diff(v,u)
        actual = diff(z['decision'][1],a['decision'][1])
        if h<=len(r['ref']):
            w = r['ref'][h-1][1]
            g,p,loss = diff(w,u),float(w!=v),diff(w,v)
            require(abs(g-loss-net)<1e-8,r['id'])
        rows.append([d,h-d,p,abs(loss),g,loss,net,actual,len(b.piece_map())])
    return rows


def collect(folder):
    contract = verified(folder/'contract.json',CONTRACT)
    cfg = json.loads(contract)
    for name,digest in cfg['files'].items():
        verified(folder/name,digest)
    blocked = set()
    for path,digest in json.loads((folder/'provenance.json').read_bytes())['excluded'].items():
        raw = verified(Path(path),digest)
        if path.endswith('.epd'):
            blocked.update(chess.Board(s).epd() for s in raw.decode().splitlines())
        else:
            data = json.loads(raw)
            for item in data.get('roots',[]) if isinstance(data,dict) else data:
                blocked.update(chess.Board(item[k]).epd() for k in ('start_fen','fen'))
    groups,roots,starts,games = set(),set(),set(),set()
    rows = []
    labels = 0
    for i,line in enumerate((folder/'roots.jsonl').read_bytes().splitlines()):
        root = json.loads(line)
        r = json.loads((folder/'records'/f'{i:05d}.json').read_bytes())
        ck = r.pop('checksum')
        require(sha(encode(r))==ck and r['key']==sha(contract+line) and r['id']==root['id'],i)
        a,z = r['lanes'][1]
        require(r['ref'][:len(a['trace'])]==a['trace'] and r['short']==(len(r['ref'])<len(z['trace']))
                and not r['limit'],i)
        for q,t in zip(r['lanes'][0],(a,z)):
            require(q['trace']==t['trace'][:len(q['trace'])],i)
        b = chess.Board(root['fen'])
        s = chess.Board(root['start_fen']).epd()
        group = sha(s.encode())
        primary = i<cfg['primary']
        require(group==root['group'] and primary==(root['cohort']=='primary'),i)
        require(not primary or group not in groups,i)
        groups.add(group)
        starts.add(s)
        roots.add(b.epd())
        games.add(tuple(root['source'][:2]))
        labels += len(r['scores'])
        rows.append((primary,group,root['phase'],Path(root['source'][0]).parent.name if root['source'][0].endswith('.zst') else 'games.jsonl',measure(r,b)))
    require(not (starts&roots or (starts|roots)&blocked),'EPD reuse')
    require(len(roots)==len(games)==len(rows)==cfg['count'],'coverage')
    print('verified',len(rows),'groups',len(groups),'labels',labels)
    return tuple(map(np.array,zip(*rows)))


def summarize(x,groups,strata):
    # Keep direct comparisons on all roots. Use equal-depth measures only
    # when the reference reaches the required depth at that cap.
    valid = np.isfinite(x[:,:,5])
    y = np.nan_to_num(x)
    y = np.concatenate([y,valid[:,:,None],np.ones((*valid.shape,1))],axis=2)
    if groups is not None:
        unique,idx = np.unique(groups,return_inverse=True)
        agg = np.zeros((len(unique),*y.shape[1:]))
        np.add.at(agg,idx,y)
        y = agg
        strata = np.ones(len(y))
    draws = bootstrap(y,strata,4000,20261223)
    ratios = []
    for j in (1,0):
        d,h,p,a,g,loss,net,actual,_,valid_count,total = draws[:,j,:].T
        ratio = loss/a
        ratios.append(ratio)
        mask = valid[:,j]
        depth = d[0]/total[0]
        amp = x[mask,j,2]
        piece_A = np.average(4.41704+.23867*(x[mask,j,8]-16),weights=amp)
        print('cap',j,'valid',sum(mask),'control depth',depth)
        print('B',bounds(ratio),'D',bounds(loss/valid_count),'G',bounds(g/valid_count))
        print('H',bounds(h/total),'P',bounds(p/valid_count),'A',bounds(a/p))
        print('completed',bounds(net/total),'actual',bounds(actual/total))
        print('forecast H P A G',.20550+.02021*(depth-9),.12453+.01571*(depth-9),
              round(piece_A,4),round(.460983*(.20550+.02021*(depth-9)),5))
        v = x[mask,j,5]
        severe = abs(v)>=25
        print('active, severe, mass share, B SD',sum(v!=0),sum(severe),
              abs(v[severe]).sum()/abs(v).sum(),np.std(ratio[1:],ddof=1))
    print('B shift',bounds(ratios[0]-ratios[1]))


def contrast(main,group,phase,source,x):
    _,idx = np.unique(group,return_inverse=True)
    for j in (1,0):
        y = np.nan_to_num(x[:,j,5])
        sums = np.zeros((idx.max()+1,4))
        np.add.at(sums,idx,np.column_stack([y*main,abs(y)*main,y*~main,abs(y)*~main]))
        a,b,c,d = bootstrap(sums,np.ones(len(sums)),4000,20261224).T
        print('B supplemental minus primary',j,bounds(c/d-a/b))
        for name,mask in [('primary',main),('supplement',~main)]:
            v = y[mask]
            for label,m in [('all',np.ones(len(v),bool)),('severe',abs(v)>=25),
                            ('smaller',abs(v)<25)]+[(s,phase[mask]==s) for s in np.unique(phase)]:
                t = v[m]
                print(name,label,'loss/gain counts',sum(t>0),sum(t<0),'B, contribution',
                      np.round([t.sum()/abs(t).sum(),t.sum()/abs(v).sum()],4))
    print('supplement by archive')
    for s in np.unique(source[~main]):
        v = x[(source==s)&~main,1,5]
        print(s,len(v),np.nansum(v)/np.nansum(abs(v)))


def report(data):
    main,group,phase,source,x = data
    print('primary',sum(main))
    summarize(x[main],None,phase[main])
    for src in np.unique(source[main]):
        m = main&(source==src)&np.isfinite(x[:,1,5])
        y = x[m,1,5]
        print('primary',src,len(y),'D B',y.mean(),y.sum()/abs(y).sum())
    for name,m in [('supplement',~main),('expanded',np.ones(len(main),bool))]:
        print(name,sum(m),'groups',len(np.unique(group[m])))
        summarize(x[m],group[m],None)


    contrast(*data)


if __name__=='__main__':
    report(collect(Path(sys.argv[1])))
