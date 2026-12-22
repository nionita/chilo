"""Extend saved D2 controls and score only missing Stockfish 1M decisions."""
import concurrent.futures as cf
import fcntl
import json
import os
from pathlib import Path
import sys
import time
import chess
import chess.engine
from pipeline import encode, require, sha, verified, SF, ENGINE, package, extend, completed
from shallow_report import records

BASE = Path.cwd().parent
PKG = BASE/'cloud-packages/chilo-fp-10k-20261221'
HELPER = BASE/'futility-results-20261221'
QUEUE = '107ef9a439eaf4d67765d36aedb3790cbfdccb2ef09045b27ba2e5a34bbdc838'


def needed(job,ref,known):
    moves = set(job['missing'])
    def pair(a,b):
        if a!=b:
            moves.update((a,b))
    for a,b in zip(ref[3:11],ref[4:12]):
        pair(a[1],b[1])
    for q in job['lanes'][1:]:
        for a,b in zip(ref[3:12],q['trace'][3:12]):
            pair(a[1],b[1])
        for cap in (400000,500000,640000,800000,1000000,1280000):
            t = q['trace'] if cap==1280000 else completed(q['trace'],cap)
            if len(t)<=len(ref):
                pair(ref[len(t)-1][1],t[-1][1])
    return sorted(moves-known.keys())


def read(path,key,row):
    job = row['job']
    data = json.loads(path.read_bytes())
    checksum = data.pop('checksum')
    ref = data['ref']
    require(sha(encode(data))==checksum and data['key']==key and data['id']==job['id']
            and ref[:len(job['ref'])]==job['ref'] and data['short']==(len(ref)<job['target'])
            and sorted(data['scores'])==needed(job,ref,row['scores']),path)
    for u,q in data['scores'].items():
        require(q['pv'][0]==u and q['nodes']>0 and (q['cp'] is None)!=(q['mate'] is None),path)
    return data


def work(task):
    import engine
    i,path,key,row = task
    root,job = row['root'],row['job']
    ref = extend(PKG,root,job)
    missing = needed(job,ref,row['scores'])
    scores = {}
    if missing:
        board = chess.Board(root['start_fen'])
        for u in root['history']:
            board.push_uci(u)
        require(board.fen(en_passant='fen')==root['fen'],i)
        with engine.UciEngine(HELPER/'stockfish-16',{'Threads':1,'Hash':64}) as e:
            for u in missing:
                scores[u] = engine.reference_search(e,board,board.turn,chess.engine.Limit(nodes=1000000),
                                                    board.parse_uci(u))
    data = dict(id=root['id'],key=key,ref=ref,scores=scores,short=len(ref)<job['target'])
    data['checksum'] = sha(encode(data))
    tmp = path.with_suffix('.tmp')
    with tmp.open('wb') as f:
        f.write(encode(data))
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)
    read(path,key,row)
    if data['short']:
        print('short attribution',i,len(ref),job['target'])
    return len(missing)


def main():
    lock = open('lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    verified(HELPER/'stockfish-16',SF)
    verified(HELPER/'engine.py',ENGINE)
    sys.path.insert(0,str(HELPER))
    import engine
    cfg,roots = package(PKG)
    for name in ('probe','weights.bin'):
        verified(PKG/name,(cfg['files']|cfg['inputs'])[name])
    contract = sha(Path('SHA256SUMS').read_bytes())
    todo = []
    labels = saved = cached = extensions = missing = 0
    lines = verified(Path('queue'),QUEUE).splitlines()
    for line,(i,row,_) in zip(lines,records(BASE/'fp-shallow-20261222'),strict=True):
        job = json.loads(line)
        require(job['index']==i and job['id']==row['root']['id'] and row['root']==roots[i],i)
        for u,q in row['scores'].items():
            require(q['nodes']>0 and q['pv'][0]==u,i)
        cached += len(row['scores'])
        extensions += job['target']>len(job['ref'])
        missing += len(job['missing'])
        path = Path('records')/f'{i:04d}.json'
        key = sha(contract.encode()+line+encode(row))
        row['job'] = job
        if path.exists():
            labels += len(read(path,key,row)['scores'])
            saved += 1
        else:
            todo.append((i,path,key,row))
    require((len(lines),cached,extensions,missing)==(10000,19189,3592,1021),'unexpected inputs')
    print(time.ctime(),'verified',saved,'pending',len(todo),'workers 6, cached',cached,
          'extensions',extensions,'initial missing',missing)
    if '--check' in sys.argv:
        return
    Path('pid').write_text(str(os.getpid())+'\n')
    start = last = time.monotonic()
    active = {}
    pos = count = 0
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        while True:
            while len(active)<6 and pos<len(todo) and not Path('STOP').exists():
                active[pool.submit(work,todo[pos])] = todo[pos][0]
                pos += 1
            if not active:
                break
            done,_ = cf.wait(active,timeout=10,return_when=cf.FIRST_COMPLETED)
            for future in done:
                i = active.pop(future)
                try:
                    labels += future.result()
                except Exception:
                    print('failed root',i)
                    raise
                count += 1
            now = time.monotonic()
            if now-last>=30 or (done and (count<=3 or count==len(todo))):
                eta = round((now-start)*(10000-saved-count)/count/60,1) if count else '?'
                print(time.ctime(),saved+count,'/ 10000 roots saved, new labels',labels,'ETA minutes',eta)
                last = now
    print(time.ctime(),'full','complete' if count==len(todo) else 'paused',
          'seconds',round(time.monotonic()-start,1))


if __name__=='__main__':
    main()
