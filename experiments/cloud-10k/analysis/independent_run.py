"""Fresh D3 replication. One root per task and at most four engine processes."""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
import chess.engine
import engine
from pipeline import encode, require, sha, verified, extend

CAPS = (320000,1280000)


def search(root,lane,cap):
    fp = 2 if lane=='off' else 3
    cmd = ['./probe','weights.bin','250','300',str(174 if fp==2 else 0),'501','752','0','5','3']
    request = '\n'.join([f'{fp} 64 {cap} 0 0 - 0 0',root['start_fen'],root['fen'],' '.join(root['history']),''])
    raw = subprocess.check_output(cmd,input=request,text=True,timeout=240)
    depth = 64
    lines = raw.splitlines()
    tag, move, score, h, total, completed, _, _, *cuts = lines.pop().split()
    marker, partial, interrupted, count, discarded = lines.pop().split()
    trace = []
    for line in lines:
        d, n, u, s = line.split()
        require(int(d) == len(trace)+1, 'Iteration gap')
        trace.append([int(n), u, int(s)])
    lower = bool(int(partial))
    limit = len(trace)==depth
    require(tag=='result' and marker=='partial' and trace and len(trace)+lower==int(h)
            and trace[-1][0]==int(completed)<=int(total)<=cap
            and (int(total)==cap or (limit and int(total)==int(completed)))
            and (lower or trace[-1][1:]==[move,int(score)])
            and (not lower or (int(interrupted)==int(h) and int(count)>0))
            and not any(map(int,cuts[fp:])), f"Invalid result {root['id']} {lane} {cap} {raw}")
    return dict(trace=trace, nodes=int(total), cuts=list(map(int,cuts)), depth_limit=limit,
                decision=[int(h),move,int(score)], lower_bound=lower,
                interrupted=[int(interrupted),int(count),discarded])


def measure(root):
    board = chess.Board(root['start_fen'])
    for move in root['history']:
        board.push_uci(move)
    require(board.fen(en_passant='fen')==root['fen'] and board.legal_moves.count()>1 and
            not board.is_game_over(claim_draw=True),root['id'])
    lanes = [[search(root,m,b) for m in ('off',0)] for b in CAPS]
    for small,large in zip(*lanes):
        require(small['trace']==large['trace'][:len(small['trace'])],'prefix')
    off,on = lanes[1]
    ref = extend(Path.cwd(),root,dict(id=root['id'],ref=off['trace'],target=len(on['trace'])))
    needed = set()
    for control,candidate in lanes:
        h = len(candidate['trace'])
        u = control['trace'][-1][1]
        z = candidate['trace'][-1][1]
        for pair in [(u,z),(control['decision'][1],candidate['decision'][1])]:
            if pair[0]!=pair[1]:
                needed.update(pair)
        if h<=len(ref) and len({u,z,ref[h-1][1]})>1:
            needed.update((u,z,ref[h-1][1]))
    scores = {}
    for move in sorted(needed):
        with engine.UciEngine(Path.cwd()/'stockfish-16',{'Threads':1,'Hash':64}) as e:
            q = engine.reference_search(e,board,board.turn,chess.engine.Limit(nodes=1000000),board.parse_uci(move))
        require(q['nodes']>0 and q['pv'][0]==move,move)
        scores[move] = q
    return dict(id=root['id'],lanes=lanes,ref=ref,short=len(ref)<len(on['trace']),
                limit=any(q['depth_limit'] for group in lanes for q in group),scores=scores)


def save(path,data):
    temp = path.with_suffix('.tmp')
    with temp.open('wb') as stream:
        stream.write(encode(dict(data,checksum=sha(encode(data)))))
        stream.flush()
        os.fsync(stream.fileno())
    temp.replace(path)


def work(task):
    path,line,key = task
    root = json.loads(line)
    if path.exists():
        data = json.loads(path.read_bytes())
        check = data.pop('checksum')
        require(sha(encode(data))==check and data['key']==key and data['id']==root['id'],path)
    else:
        for attempt in range(3):
            try:
                data = dict(key=key,**measure(root))
                save(path,data)
                break
            except Exception:
                print(time.ctime(),'retry',attempt+1,root['id'],traceback.format_exc(),flush=True)
                if attempt==2:
                    raise
                time.sleep(2**attempt)
    return len(data['scores']),data['short'],data['limit']


def main():
    lock = open('lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    contract = Path('contract.json').read_bytes()
    cfg = json.loads(contract)
    for file,digest in cfg['files'].items():
        verified(Path(file),digest)
    require(cfg['runtime']==[sys.version,chess.__version__],'runtime')
    deadline = float(sys.argv[1])
    lines = Path('roots.jsonl').read_bytes().splitlines()
    require(len(lines)==cfg['count'],'root count')
    print(time.ctime(),'contract',sha(contract),'4 workers, deadline',time.ctime(deadline),
          'primary',cfg['primary'],'total',len(lines),flush=True)
    tasks = [(Path(f'records/{i:05d}.json'),line,sha(contract+line)) for i,line in enumerate(lines)]
    start = last = time.time()
    saved = short = limit = grade = fresh = 0
    for attempt in range(2):
        bad = []
        sent = 0
        pending = {}
        def active():
            return time.time()<deadline and not Path('STOP').exists()
        with ThreadPoolExecutor(4) as pool:
            while pending or sent<len(tasks):
                while len(pending)<4 and sent<len(tasks) and active():
                    task = tasks[sent]
                    exists = task[0].exists()
                    pending[pool.submit(work,task)] = task,exists
                    sent += 1
                if not pending:
                    break
                ready,_ = wait(pending,timeout=10,return_when=FIRST_COMPLETED)
                for f in ready:
                    task,exists = pending.pop(f)
                    try:
                        count,capped,ceiling = f.result()
                    except Exception:
                        print('unresolved',task[0],traceback.format_exc(),flush=True)
                        bad.append(task)
                        continue
                    saved += 1
                    fresh += int(not exists)
                    short += capped
                    limit += ceiling
                    grade += count
                now = time.time()
                if saved<len(lines) and (now-last>=30 or (ready and saved in (1,cfg['primary']))):
                    last = now
                    print(time.ctime(),saved,'/',len(lines),'new',fresh,'SF labels',grade,
                          'short',short,'ceiling',limit,'unresolved',len(bad),
                          'minutes left in time budget',round(max(0,deadline-now)/60,1),flush=True)
        if sent<len(tasks) or not bad or not active():
            break
        tasks = bad
    print(time.ctime(),'Complete' if saved==len(lines) else 'Paused; resume same contract',
          saved,'/',len(lines),'SF labels',grade,'short',short,'ceiling',limit,'unresolved',len(bad),'elapsed seconds',round(time.time()-start),flush=True)


if __name__=='__main__':
    main()
