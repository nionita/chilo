"""Restartable local completion of the deep D3 grid, actual decisions first."""
from pathlib import Path
import concurrent.futures as cf
import fcntl
import json
import os
import sys
import time
import chess.engine
from pipeline import verified, require, encode, sha, SF, ENGINE, extend, package
from grid_return import need

QUEUE = 'ac01a77424c89eca82d93e6311885dcb41bb3c2b06b03420a8de93623981746a'


def actual(job):
    moves = set()
    for group in job['actual']:
        if len(set(group))>1:
            moves.update(group)
    return sorted(moves-job['scores'].keys())


def result(folder,line,stage,make=False):
    job = json.loads(line)
    root = job['root']
    key = sha((folder/'contract').read_bytes()+line+bytes([stage]))
    path = folder/str(stage)/f"{job['index']:04d}.json"
    start = job['ref']
    if stage==2:
        job['scores'].update(result(folder,line,1)['scores'])
    if path.exists():
        r = json.loads(path.read_bytes())
        check = r.pop('checksum')
        require(check==sha(encode(r)) and r['key']==key,path)
    else:
        require(make,path)
        import engine
        pkg = folder.parent/'cloud-packages/chilo-fp-10k-20261221'
        ref = start if stage==1 else extend(pkg,root,job)
        missing = actual(job) if stage==1 else need(job,ref)
        scores = {}
        if missing:
            b = chess.Board(root['start_fen'])
            for u in root['history']:
                b.push_uci(u)
            require(b.fen(en_passant='fen')==root['fen'],path)
            for u in missing:
                with engine.UciEngine(folder.parent/'futility-results-20261221/stockfish-16',{'Threads':1,'Hash':64}) as e:
                    scores[u] = engine.reference_search(e,b,b.turn,chess.engine.Limit(nodes=1000000),b.parse_uci(u))
        r = dict(key=key,ref=ref,scores=scores)
    require(r['ref'][:len(start)]==start and sorted(r['scores'])==
            (actual(job) if stage==1 else need(job,r['ref'])),path)
    for u,q in r['scores'].items():
        require(q['nodes']>0 and q['pv'][0]==u and (q['cp'] is None)!=(q['mate'] is None),path)
    if make and not path.exists():
        tmp = path.with_suffix('.tmp')
        tmp.write_bytes(encode(dict(r,checksum=sha(encode(r)))))
        tmp.replace(path)
    return r


def run(folder):
    lock = (folder/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    helper = folder.parent/'futility-results-20261221'
    verified(helper/'stockfish-16',SF)
    verified(helper/'engine.py',ENGINE)
    sys.path.insert(0,str(helper))
    import engine
    pkg = folder.parent/'cloud-packages/chilo-fp-10k-20261221'
    cfg,_ = package(pkg)
    verified(pkg/'probe',cfg['files']['probe'])
    verified(pkg/'weights.bin',cfg['inputs']['weights.bin'])
    contract = json.loads((folder/'contract').read_bytes())
    for name,digest in contract.items():
        verified(folder/name,digest)
    lines = verified(folder/'queue',QUEUE).splitlines()
    def task(line):
        if (folder/'STOP').exists():
            return None
        for retry in range(3):
            try:
                r = result(folder,line,stage,True)
                return len(r['scores']),int(len(r['ref'])<json.loads(line)['target'])
            except Exception:
                if retry==2:
                    raise
                time.sleep(2)
    with cf.ThreadPoolExecutor(4) as pool:
        for stage in (1,2):
            start = last = time.monotonic()
            count = labels = short = 0
            print(time.ctime(),'stage',stage,'starting')
            for f in cf.as_completed([pool.submit(task,line) for line in lines]):
                v = f.result()
                if v is None:
                    print('STOP, resume same directory')
                    return
                count += 1
                labels += v[0]
                short += v[1]
                now = time.monotonic()
                if now-last>=30 or count==len(lines):
                    print(time.ctime(),'stage',stage,count,'/',len(lines),'new scores',labels,
                          'short refs',short,'elapsed seconds',round(now-start))
                    last = now
    print('Complete')


if __name__=='__main__':
    run(Path(sys.argv[1]).resolve())
