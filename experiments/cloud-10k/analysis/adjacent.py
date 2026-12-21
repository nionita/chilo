"""Supplement frozen D2 labels for all available adjacent depths 4 through 12."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import fcntl
import json
import os
import sys
import time

import chess
import chess.engine
from pipeline import ENGINE, SF, encode, jobs, load, package, require, sha, verified

BUDGETS = (200000, 1000000)


def check(scores, moves):
    require(set(scores)==set(moves), 'move set mismatch')
    for u, pair in scores.items():
        require(len(pair)==2 and all(q['nodes']>0 and q['pv'][0]==u for q in pair),u)


def read(path, contract, moves):
    data = json.loads(path.read_bytes())
    checksum = data.pop('checksum')
    require(sha(encode(data))==checksum and data['contract']==contract, str(path))
    check(data['scores'], moves)
    return data['scores']


def main(out):
    base = out.parent
    old = base/'fp-10k-analysis-20261221'
    helper = base/'futility-results-20261221'
    lock = (out/'lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
    _,roots = package(base/'cloud-packages/chilo-fp-10k-20261221')
    verified(helper/'stockfish-16',SF)
    verified(helper/'engine.py',ENGINE)
    sys.path.insert(0,str(helper))
    import engine
    todo = []
    manifest = []
    for i,(job,r) in enumerate(zip(jobs(old),roots,strict=True)):
        name = f'{i:04d}.json'
        row = load(old/name,job)
        require(job['id']==r['id'],i)
        check(row['scores'],row['scores'].keys())
        choices = [t[1] for t in row['ref'][3:12]]
        moves = sorted(set(choices)-row['scores'].keys()) if len(set(choices))>1 else []
        entry = dict(id=r['id'],source=sha(encode(row)),choices=choices,moves=moves,
                     budgets=BUDGETS,judge=SF,helper=ENGINE)
        manifest.append(entry)
        if moves:
            path = out/name
            key = sha(encode(entry))
            if path.exists():
                read(path,key,moves)
            else:
                todo.append((r,path,key,moves))
    total = sum(len(e['moves']) for e in manifest)
    require(len(manifest)==10000 and total==5646,'unexpected population')
    receipt = out/'manifest.json'
    if receipt.exists():
        verified(receipt,sha(encode(manifest)))
    else:
        tmp = receipt.with_suffix('.tmp')
        tmp.write_bytes(encode(manifest))
        tmp.replace(receipt)
    left = sum(len(t[-1]) for t in todo)
    print(time.ctime(),'verified 10000 roots;',total-left,'saved,',left,'pending on',len(todo),'roots')
    if (out/'STOP').exists() or '--check' in sys.argv:
        return

    def work(task):
        root,path,key,moves = task
        board = chess.Board(root['start_fen'])
        for u in root['history']:
            board.push_uci(u)
        require(board.fen(en_passant='fen')==root['fen'],root['id'])
        with engine.UciEngine((helper/'stockfish-16').resolve(),{'Threads':1,'Hash':64}) as e:
            scores = {u:[engine.reference_search(e,board,board.turn,chess.engine.Limit(nodes=b),
                                                 board.parse_uci(u)) for b in BUDGETS] for u in moves}
        check(scores,moves)
        data = dict(id=root['id'],contract=key,scores=scores)
        data['checksum'] = sha(encode(data))
        tmp = path.with_suffix('.tmp')
        with tmp.open('wb') as f:
            f.write(encode(data))
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
        read(path,key,moves)
        return len(moves)

    import concurrent.futures as cf
    start = last = time.monotonic()
    active = {}
    pos = count = 0
    (out/'judge.pid').write_text(str(os.getpid())+'\n')
    with ThreadPoolExecutor(max_workers=2) as pool:
        while True:
            while len(active)<2 and pos<len(todo) and not (out/'STOP').exists():
                active[pool.submit(work,todo[pos])] = todo[pos][0]['id']
                pos += 1
            if not active:
                break
            done,_ = cf.wait(active,timeout=10,return_when=cf.FIRST_COMPLETED)
            for future in done:
                rid = active.pop(future)
                try:
                    count += future.result()
                except Exception:
                    print('failed',rid)
                    raise
            now = time.monotonic()
            if now-last>=30 or (done and count<=6):
                eta = round((now-start)*(left-count)/count/60,1) if count else '?'
                print(time.ctime(),total-left+count,'/',total,'moves saved, ETA minutes',eta)
                last = now
    print(time.ctime(),'complete' if count==left else 'paused',total-left+count,'/',total)


if __name__=='__main__':
    main(Path(__file__).resolve().parent.parent)
