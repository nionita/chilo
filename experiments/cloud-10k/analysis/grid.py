"""Three independent root workers. Freeze alongside grid_inputs and the original probe interface."""
import concurrent.futures as cf
import fcntl
import json
import os
from pathlib import Path
import sys
import time

import chess
import chess.engine
import adjacent
from pipeline import encode, extend, GRID, package, require, sha, verified, SF, ENGINE
from run import probe

MARGINS = [50,100,300,450,600]
OUT = Path(__file__).resolve().parent.parent
PKG = OUT.parent/'cloud-packages/chilo-fp-10k-20261221'
HELPER = OUT.parent/'futility-results-20261221'


def wanted(row, lanes, ref):
    moves = set()
    off = row['lanes'][0]
    def pair(a,b):
        if a!=b:
            moves.update((a,b))
    for q in row['lanes'][1:] + lanes:
        for a,b in zip(ref[3:12],q['trace'][3:12]):
            pair(a[1],b[1])
        pair(off['decision'][1],q['decision'][1])
        for cap in GRID:
            def at(t):
                return t if cap==320000 else [x for x in t if x[0]<cap]
            a,b = at(off['trace']),at(q['trace'])
            pair(a[-1][1],b[-1][1])
            if len(b)<=len(ref):
                pair(ref[len(b)-1][1],b[-1][1])
    return sorted(moves-set(row['known']))


def read(path,row,key):
    result = json.loads(path.read_bytes())
    checksum = result.pop('checksum')
    require(sha(encode(result))==checksum and result['key']==key and
            result['id']==row['root']['id'] and [q['lane'] for q in result['lanes']]==MARGINS
            and result['ref'][:len(row['ref'])]==row['ref'],str(path))
    adjacent.check(result['scores'],wanted(row,result['lanes'],result['ref']))
    return len(result['scores'])


def worker(task):
    import engine
    path,row,key = task
    root = row['root']
    board = chess.Board(root['start_fen'])
    for u in root['history']:
        board.push_uci(u)
    require(board.fen(en_passant='fen')==root['fen'],root['id'])
    legal = {m.uci() for m in board.legal_moves}
    lanes = []
    for m in MARGINS:
        q = probe(root,m,64,320000)
        require(q['decision'][1] in legal and all(v in legal for _,v,_ in q['trace']),root['id'])
        lanes.append(dict(q,lane=m,budget=320000))
    target = max(len(q['trace']) for q in lanes)
    ref = extend(PKG,root,dict(ref=row['ref'],target=target,id=root['id']))
    moves = wanted(row,lanes,ref)
    scores = {}
    if moves:
        with engine.UciEngine(HELPER/'stockfish-16',{'Threads':1,'Hash':64}) as e:
            for u in moves:
                scores[u] = [engine.reference_search(e,board,board.turn,chess.engine.Limit(nodes=b),
                                                      board.parse_uci(u)) for b in adjacent.BUDGETS]
    adjacent.check(scores,moves)
    data = dict(id=root['id'],key=key,lanes=lanes,ref=ref,scores=scores,short=len(ref)<target)
    data['checksum'] = sha(encode(data))
    tmp = path.with_suffix('.tmp')
    with tmp.open('wb') as f:
        f.write(encode(data))
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)
    if data['short']:
        print('short attribution',root['id'])
    return read(path,row,key)


def main():
    lock = (OUT/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    cfg,roots = package(PKG)
    for name in ('probe','weights.bin'):
        verified(PKG/name,(cfg['files']|cfg['inputs'])[name])
    verified(HELPER/'stockfish-16',SF)
    verified(HELPER/'engine.py',ENGINE)
    sys.path.insert(0,str(HELPER))
    import engine
    os.chdir(PKG)
    receipt = json.loads((OUT/'receipt').read_bytes())
    lines = verified(OUT/'inputs.jsonl',receipt['inputs']).splitlines()
    contract = sha((OUT/'runner/SHA256SUMS').read_bytes())
    todo = []
    moves = 0
    for i,(line,r) in enumerate(zip(lines,roots,strict=True)):
        row = json.loads(line)
        require(row['root']==r,i)
        key = sha(contract.encode()+line)
        path = OUT/'records'/f'{i:04d}.json'
        if path.exists():
            moves += read(path,row,key)
        else:
            todo.append((path,row,key))
    saved = len(roots)-len(todo)
    print(time.ctime(),'verified',saved,'pending',len(todo),'new labels saved',moves)
    pilot = '--pilot' in sys.argv
    if pilot:
        for q in json.loads(lines[0])['lanes']:
            expected = dict(q)
            m = expected.pop('lane')
            expected.pop('budget')
            require(probe(roots[0],m,64,320000)==expected,('parity',m))
        print('all four 320k controls matched')
        todo = todo[:3]
    if '--check' in sys.argv:
        return
    (OUT/'pid').write_text(str(os.getpid())+'\n')
    start = last = time.monotonic()
    active = {}
    count = pos = 0
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        while True:
            while len(active)<3 and pos<len(todo) and not (OUT/'STOP').exists():
                active[pool.submit(worker,todo[pos])] = todo[pos][1]['root']['id']
                pos += 1
            if not active:
                break
            done,_ = cf.wait(active,timeout=10,return_when=cf.FIRST_COMPLETED)
            for future in done:
                name = active.pop(future)
                try:
                    moves += future.result()
                except BaseException:
                    print('failed',name)
                    raise
                count += 1
            now = time.monotonic()
            if now-last>=30 or (done and (count<=3 or count==len(todo))):
                eta = round((now-start)*(len(todo)-count)/count/60,1) if count else '?'
                print(time.ctime(),saved+count,'/ 10000 roots saved, new labels',moves,'ETA minutes',eta)
                last = now
    print(time.ctime(),'pilot done' if pilot else ('complete' if count==len(todo) else 'paused'))


if __name__=='__main__':
    main()
