"""One independently recoverable Stockfish search per selected move."""
import concurrent.futures as cf
import fcntl
import json
import os
from pathlib import Path
import sys
import time

import chess
import chess.engine
from pipeline import ENGINE, SF, encode, require, sha, verified

OUT = Path(__file__).resolve().parent.parent
HELPER = OUT.parent/'futility-results-20261221'
CAP = 6000000


def validate(task):
    path, root, move, key = task
    data = json.loads(path.read_bytes())
    checksum = data.pop('checksum')
    q = data['score']
    require(sha(encode(data))==checksum and data['key']==key and data['id']==root['id']
            and data['move']==move and q['pv'][0]==move and q['nodes']>0
            and (q['cp'] is None)!=(q['mate'] is None),str(path))


def search(task):
    import engine
    path,root,move,key = task
    board = chess.Board(root['start_fen'])
    for u in root['history']:
        board.push_uci(u)
    require(board.fen(en_passant='fen')==root['fen'],root['id'])
    with engine.UciEngine(HELPER/'stockfish-16',{'Threads':1,'Hash':64}) as e:
        q = engine.reference_search(e,board,board.turn,chess.engine.Limit(nodes=CAP),board.parse_uci(move))
    record = dict(key=key,id=root['id'],move=move,budget=CAP,score=q)
    record['checksum'] = sha(encode(record))
    tmp = path.with_suffix('.tmp')
    with tmp.open('wb') as stream:
        stream.write(encode(record))
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(path)
    validate(task)


def main():
    lock = (OUT/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    verified(HELPER/'stockfish-16',SF)
    verified(HELPER/'engine.py',ENGINE)
    sys.path.insert(0,str(HELPER))
    import engine
    contract = sha((OUT/'runner/SHA256SUMS').read_bytes())
    pending = []
    queue = json.loads((OUT/'queue.json').read_bytes())
    for item in queue:
        for move in item['moves']:
            path = OUT/'records'/f"{item['index']:04d}-{move}.json"
            task = (path,item['root'],move,sha(encode([contract,item,move,CAP])))
            if path.exists():
                validate(task)
            else:
                pending.append(task)
    total = sum(len(item['moves']) for item in queue)
    require(total==7098 and len(queue)==2958,'population')
    saved = total-len(pending)
    print(time.ctime(),'verified',saved,'pending',len(pending),'workers 3, nodes',CAP)
    if '--check' in sys.argv:
        return
    (OUT/'pid').write_text(str(os.getpid())+'\n')
    start = last = time.monotonic()
    active = {}
    count = pos = 0
    with cf.ThreadPoolExecutor(max_workers=3) as pool:
        while True:
            while len(active)<3 and pos<len(pending) and not (OUT/'STOP').exists():
                active[pool.submit(search,pending[pos])] = pending[pos][0]
                pos += 1
            if not active:
                break
            done,_ = cf.wait(active,timeout=10,return_when=cf.FIRST_COMPLETED)
            for future in done:
                path = active.pop(future)
                try:
                    future.result()
                except Exception:
                    print('failed',path)
                    raise
                count += 1
            now = time.monotonic()
            if now-last>=30 or (done and count<=6):
                eta = round((now-start)*(len(pending)-count)/count/60,1) if count else '?'
                print(time.ctime(),saved+count,'/',total,'moves saved, ETA minutes',eta)
                last = now
    print(time.ctime(),'complete' if saved+count==total else 'paused',saved+count,'/',total)


if __name__=='__main__':
    main()
