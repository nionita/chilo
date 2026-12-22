"""Offline verified 1.28M import, paired depth report and missing 1M label inventory."""
import sys
import json
import tarfile
from pathlib import Path
from collections import Counter
import chess
import numpy as np
from shallow_report import records
from pipeline import completed, verified, encode, sha, require, CONTRACT
from model import bootstrap, bounds

ARCHIVE = 'c03d2dbf97af613a104aab3d803641f83c4afabac1f4ba5c4d41a96b206df245'
RUN = '710caed7d656f8002137bc92aa14ff8440297fe02ccfb36af839459ea0698025'


def ingest(base,output):
    source = Path.home()/'Tune/futility/cloud-10k/chilo-fp-deep-20261221-results.tgz'
    verified(source,ARCHIVE)
    prev = base/'fp-margin-grid-20261221'
    lines = verified(prev/'inputs.jsonl',json.loads((prev/'receipt').read_bytes())['inputs']).splitlines()
    counts = Counter()
    observations = []
    output.mkdir()
    with tarfile.open(source,'r|gz') as f, (output/'queue.tmp').open('wb') as stream:
        def take(name):
            item = f.next()
            require(item.isfile() and item.name==name and item.size<1000000,name)
            return f.extractfile(item).read()
        manifest = take('manifest.json')
        cfg = json.loads(manifest)
        require(sha(manifest)==RUN and cfg['parent_contract']==CONTRACT and
                take('run/contract')==RUN.encode(),'contract')
        for line,(i,row,t) in zip(lines,records(base/'fp-shallow-20261222'),strict=True):
            prevrow = json.loads(line)
            root = row['root']
            data = json.loads(take(f'run/{i:04d}.json'))
            checksum = data.pop('checksum')
            lanes = data['results']
            require(checksum==sha(encode(data)) and data['contract']==RUN and
                    data['id']==root['id'] and root==prevrow['root'] and
                    [q['lane'] for q in lanes]==cfg['lanes'],i)
            legal = {m.uci() for m in chess.Board(root['fen']).legal_moves}
            ties = []
            for old,q in zip(prevrow['lanes'],lanes,strict=True):
                tr = q['trace']
                h,u,s = q['decision']
                require(tr[:len(old['trace'])]==old['trace'] and q['budget']==1280000
                        and 0<len(tr)<=64 and q['depth_limit']==(len(tr)==64)
                        and tr[-1][0]<=q['nodes']<=1280000
                        and (q['nodes']==1280000 or q['depth_limit'])
                        and all(0<n and v in legal for n,v,_ in tr)
                        and all(a[0]<b[0] for a,b in zip(tr,tr[1:]))
                        and u in legal and h==len(tr)+q['lower_bound']
                        and ((q['interrupted'][0]==h and q['interrupted'][1]>0)
                             if q['lower_bound'] else [u,s]==tr[-1][1:])
                        and not any(q['cuts'][2 if q['lane']=='off' else 3:]),(i,q['lane']))
                ties.extend([q['lane'],n] for n,_,_ in tr if n in cfg['completed_grid'])
            ref = max([prevrow['ref'],lanes[0]['trace'],t['d2']],key=len)
            for trace in [prevrow['ref'],lanes[0]['trace'],t['d2']]:
                require(ref[:len(trace)]==trace,i)
            common = min(len(lanes[1]['trace']),9)
            require(lanes[1]['trace'][:common]==t['d3'][:common],i)
            target = max(len(q['trace']) for q in lanes)
            needed = set()
            def pair(u,v):
                if u!=v:
                    needed.update([u,v])
            for q in lanes[1:]:
                pair(q['decision'][1],lanes[0]['decision'][1])
            direct = needed-row['scores'].keys()
            stats = []
            for cap in [320000]+cfg['completed_grid']:
                ts = [q['trace'] if cap==1280000 else completed(q['trace'],cap) for q in lanes]
                if cap==320000:
                    ts = [q['trace'] for q in prevrow['lanes']]
                a = ts[0]
                stats.append([len(a)]+[len(z)-len(a) for z in ts[1:]])
                for b in ts[1:]:
                    pair(a[-1][1],b[-1][1])
                    if len(b)<=len(ref):
                        pair(ref[len(b)-1][1],b[-1][1])
            for a,b in zip(ref[3:11],ref[4:12]):
                pair(a[1],b[1])
            for q in lanes[1:]:
                for a,b in zip(ref[3:12],q['trace'][3:12]):
                    pair(a[1],b[1])
            missing = sorted(needed-row['scores'].keys())
            limit = any(q['depth_limit'] for q in lanes)
            counts.update(dict(roots=1,limits=int(limit),ties=len(ties),extend=int(target>len(ref)),
                               direct=len(direct),missing=len(missing),seconds=data['seconds']))
            stream.write(encode(dict(index=i,id=root['id'],ref=ref,target=target,lanes=lanes,
                                     ties=ties,missing=missing,source=checksum))+b'\n')
            observations.append((root['phase']+root['split'],stats))
        require(f.next() is None and len(observations)==10000,'size')
    (output/'queue.tmp').rename(output/'queue')
    print(counts,sha((output/'queue').read_bytes()))
    phase,stats = map(np.array,zip(*observations))
    print('caps, D2 depth, extra plies for 0/174/750')
    for b,a in zip([320000]+cfg['completed_grid'],stats.mean(0)):
        print(b,a.round(5))
    delta = bootstrap(stats[:,-1]-stats[:,0],phase,4000)
    print('1280 minus 320',[bounds(v) for v in delta.T])


if __name__=='__main__':
    ingest(Path(sys.argv[1]),Path(sys.argv[2]))
