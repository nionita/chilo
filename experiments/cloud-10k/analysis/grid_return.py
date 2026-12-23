"""Verified import of the five deep D3 lanes. No engine execution."""
import json
from pathlib import Path
import sys
import tarfile
from collections import Counter
import chess
from pipeline import completed, verified, encode, sha, require, CONTRACT
from deep_return import RUN as PAIRED
from shallow_report import records
from deep_complete import QUEUE, read

ARCHIVE = '08c4578495ad243ceeccde22c6e9e31fee01ef8116d7acd3f74e34335171e018'
RUN = 'e2c38f1961b34b0c4b74c9ac2a560148c986ff43eb2c8b21f1af8939f5926060'
NAME = 'chilo-fp-deep-grid-20261222'
CAPS = [400000,500000,640000,800000,1000000,1280000]
M = [0,50,100,174,300,450,600,750]


def traces(lanes,b):
    return [q['trace'] if b==1280000 else completed(q['trace'],b) for q in lanes]


def need(job,ref):
    needed = set()
    for b in CAPS:
        t = traces(job['lanes'],b)
        for q in t[1:]:
            moves = {q[-1][1],t[0][-1][1]}
            if len(q)<=len(ref):
                moves.add(ref[len(q)-1][1])
            if len(moves)>1:
                needed.update(moves)
    for choices in job['actual']:
        if len(set(choices))>1:
            needed.update(choices)
    return sorted(needed-job['scores'].keys())


def ingest(out):
    base = out.parent
    source = out/(NAME+'-results.tgz')
    verified(source,ARCHIVE)
    pkg = base/'cloud-packages'/NAME
    cfg = json.loads(verified(pkg/'manifest.json',RUN))
    require(cfg['parent_contract']==CONTRACT and cfg['paired_contract']==PAIRED and
            cfg['completed_grid']==CAPS,'config')
    roots = json.loads(verified(pkg/'roots.json',cfg['inputs']['roots.json']))
    prev = base/'fp-margin-grid-20261221'
    lines = verified(prev/'inputs.jsonl',json.loads((prev/'receipt').read_bytes())['inputs']).splitlines()
    gridkey = sha((prev/'runner/SHA256SUMS').read_bytes())
    deep = base/'fp-deep-analysis-20261222'
    key = sha((deep/'SHA256SUMS').read_bytes())
    queue = verified(deep/'queue',QUEUE).splitlines()
    counts = Counter()
    with tarfile.open(source,'r|gz') as f, (out/'queue.tmp').open('wb') as stream:
        def take(name):
            item = f.next()
            require(item and item.isfile() and item.name==name and item.size<1000000,name)
            return f.extractfile(item).read()
        require(sha(take('manifest.json'))==RUN and take('run/contract')==RUN.encode(),'manifest')
        for root,line,old,(i,row,_) in zip(roots,lines,queue,records(base/'fp-shallow-20261222'),strict=True):
            rid = root['id']
            name = f'{i:04d}.json'
            prevrow = json.loads(line)
            shallow = json.loads((prev/'records'/name).read_bytes())
            digest = shallow.pop('checksum')
            require(sha(encode(shallow))==digest and shallow['key']==sha(gridkey.encode()+line),i)
            prior = sha(key.encode()+old+encode(row))
            job = row['job'] = json.loads(old)
            saved = read(deep/'records'/name,prior,row)
            data = json.loads(take('run/'+name))
            checksum = data.pop('checksum')
            require(checksum==sha(encode(data)) and data['contract']==RUN and
                    rid==data['id']==shallow['id']==job['id'] and job['index']==i and
                    root==row['root']==prevrow['root'] and [q['lane'] for q in data['results']]==cfg['lanes'],i)
            legal = {m.uci() for m in chess.Board(root['fen']).legal_moves}
            order = lambda a,b: [a[0]]+sorted(a[1:]+b,key=lambda q:q['lane'])
            small = order(prevrow['lanes'],shallow['lanes'])
            lanes = order(job['lanes'],data['results'])
            for group in [small,lanes]:
                require([q['lane'] for q in group]==['off']+M,i)
            for s,q in zip(small,lanes):
                tr = q['trace']
                h,u,score = q['decision']
                require(completed(tr,320000)==s['trace'] and q['budget']==1280000 and
                        0<len(tr)<=64 and q['depth_limit']==(len(tr)==64) and
                        tr[-1][0]<=q['nodes']<=1280000 and (q['nodes']==1280000 or q['depth_limit'])
                        and all(n>0 and v in legal for n,v,_ in tr)
                        and all(a[0]<b[0] for a,b in zip(tr,tr[1:]))
                        and u in legal and h==len(tr)+q['lower_bound']
                        and ((q['interrupted'][0]==h and q['interrupted'][1]>0)
                             if q['lower_bound'] else [u,score]==tr[-1][1:])
                        and not any(q['cuts'][2 if q['lane']=='off' else 3:]),(i,q['lane']))
            ref = max(saved['ref'],shallow['ref'],key=len)
            for t in (saved['ref'],shallow['ref']):
                require(ref[:len(t)]==t,i)
            target = max(len(q['trace']) for q in lanes)
            item = dict(index=i,id=rid,root=root,ref=ref,target=target,lanes=lanes,
                        actual=[[q['decision'][1] for q in group] for group in [small,lanes]],
                        scores=row['scores']|saved['scores'],source=checksum)
            lim = any(q['depth_limit'] for q in lanes)
            ties = sum(n in CAPS for q in data['results'] for n,_,_ in q['trace'])
            counts.update(roots=1,limits=int(lim),ties=ties,extend=int(target>len(ref)),
                          missing=len(need(item,ref)),seconds=data['seconds'])
            stream.write(encode(item)+b'\n')
        require(f.next() is None and counts['roots']==10000,'size')
    (out/'queue.tmp').replace(out/'queue')
    print(counts,sha((out/'queue').read_bytes()))


if __name__=='__main__':
    ingest(Path(sys.argv[1]))
