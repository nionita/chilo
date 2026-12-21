"""Six independent root workers using the frozen pipeline and queue."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
import fcntl
import os
import sys
import time

import chess
import chess.engine
from pipeline import (ENGINE, SF, encode, extend, jobs, key, load, needed,
                      package, require, sha, verified)


def score(engine, pkg, helper, path, job, root):
    i = job['id']
    board = chess.Board(root['start_fen'])
    for u in root['history']:
        board.push_uci(u)
    require(board.fen(en_passant='fen')==root['fen'],i)
    ref = extend(pkg,root,job)
    moves = needed(job,ref)
    scores = {}
    if moves:
        with engine.UciEngine((helper/'stockfish-16').resolve(),{'Threads':1,'Hash':64}) as e:
            for u in moves:
                scores[u] = [engine.reference_search(e,board,board.turn,chess.engine.Limit(nodes=b),
                                                    board.parse_uci(u)) for b in (200000,1000000)]
    data = dict(key=key(job),ref=ref,scores=scores)
    data['checksum'] = sha(encode(data))
    tmp = path.with_suffix('.tmp')
    with tmp.open('wb') as f:
        f.write(encode(data))
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)
    load(path, job)
    return len(moves), len(ref) < job['target']


def main(pkg, helper, out):
    cfg, roots = package(pkg)
    for name in ('probe','weights.bin'):
        verified(pkg/name,(cfg['files']|cfg['inputs'])[name])
    verified(helper/'stockfish-16',SF)
    verified(helper/'engine.py',ENGINE)
    sys.path.insert(0,str(helper.resolve()))
    import engine
    lock = (out/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    todo = []
    for i,(job,root) in enumerate(zip(jobs(out),roots,strict=True)):
        require(job['id']==root['id'],i)
        path = out/f'{i:04d}.json'
        if path.exists():
            load(path,job)
        else:
            todo.append((path,job,root))
    saved = len(roots)-len(todo)
    print(time.ctime(), 'verified', saved, 'pending',len(todo),'workers 6')
    (out/'judge.pid').write_text(str(os.getpid())+'\n')
    start = last = time.monotonic()
    count = moves = short = pos = 0
    active = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        while True:
            while len(active)<6 and pos<len(todo) and not (out/'STOP').exists():
                task = todo[pos]
                active[pool.submit(score,engine,pkg,helper,*task)] = task[1]['id']
                pos += 1
            if not active:
                break
            done,_ = wait(active,timeout=10,return_when=FIRST_COMPLETED)
            for future in done:
                name = active.pop(future)
                try:
                    n, incomplete = future.result()
                except Exception:
                    print('failed',name)
                    raise
                count += 1
                moves += n
                short += incomplete
                if incomplete:
                    print('short control',name)
            now = time.monotonic()
            if now-last>=30 or count in (1,10,50,len(todo)):
                remaining = len(todo)-count
                eta = round((now-start)*remaining/count/60,1) if count else '?'
                print(time.ctime(),saved+count,'/',len(roots),'saved, session moves',moves,
                      'short controls',short,'ETA minutes',eta)
                last = now
    print('complete' if count==len(todo) else 'paused',time.ctime())


if __name__ == '__main__':
    main(*map(Path,sys.argv[1:]))
