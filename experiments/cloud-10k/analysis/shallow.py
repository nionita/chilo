"""Incremental D1/D2/D3 zero comparisons at completed iterations 3 through 9."""
import concurrent.futures as cf
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import chess
import chess.engine
from pipeline import encode, require, sha, verified, SF, ENGINE

HELPER = Path.cwd().parent/'futility-results-20261221'
POLICY = {'off':(0,250,300),'d1zero':(1,0,300),'d1':(1,250,300),
          'd2zero':(2,250,0),'d2':(2,250,300),'d3':(3,250,300)}
PAIRS = [('off','d1zero'),('d1','d2zero'),('d2','d3')]


def search(root,name,prior,force):
    if len(prior)==9 and not force:
        return prior
    fp,a,b = POLICY[name]
    req = '\n'.join([f'{fp} 9 100000000 0 0 - 0 0',root['start_fen'],root['fen'],
                     ' '.join(root['history']),''])
    cmd = ['./probe','weights.bin',str(a),str(b),'0','501','752','0','5','3']
    rows = subprocess.check_output(cmd,input=req,text=True,timeout=1800).splitlines()
    result = rows.pop().split()
    partial = rows.pop().split()
    t = []
    for line in rows:
        d,n,u,s = line.split()
        require(int(d)==len(t)+1,name)
        t.append([int(n),u,int(s)])
    require(result[0]=='result' and partial[0]=='partial' and t[:len(prior)]==prior
            and t[-1][0]==int(result[5]) and not any(map(int,result[8+fp:]))
            and (len(t)==9 or int(result[4])==100000000),(root['id'],name,result))
    return t


def need(t):
    moves = set()
    for a,b in PAIRS:
        for x,y in zip(t[a][2:9],t[b][2:9]):
            if x[1]!=y[1]:
                moves.update([x[1],y[1]])
    return moves


def read(path,key,row):
    data = json.loads(path.read_bytes())
    checksum = data.pop('checksum')
    require(sha(encode(data))==checksum and data['key']==key and data['id']==row['root']['id']
            and set(data['traces'])==set(POLICY)
            and set(data['scores'])==need(data['traces'])-row['scores'].keys(),path)
    return data


def work(task):
    import engine
    i,path,key,row = task
    root = row['root']
    t = {name:search(root,name,row.get(name,[]),i<3) for name in POLICY}
    missing = sorted(need(t)-row['scores'].keys())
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
    for u in need(t):
        q = scores.get(u) or row['scores'][u]
        require(q['nodes']>0 and q['pv'][0]==u,i)
    data = dict(id=root['id'],key=key,traces=t,scores=scores)
    data['checksum'] = sha(encode(data))
    tmp = path.with_suffix('.tmp')
    with tmp.open('wb') as f:
        f.write(encode(data))
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)
    read(path,key,row)
    if min(map(len,t.values()))<9:
        print('short',i,{k:len(v) for k,v in t.items()})
    return len(missing)


def main():
    lock = open('lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    verified(HELPER/'stockfish-16',SF)
    verified(HELPER/'engine.py',ENGINE)
    sys.path.insert(0,str(HELPER))
    import engine
    contract = sha(Path('SHA256SUMS').read_bytes())
    todo = []
    labels = saved = 0
    pilot = '--pilot' in sys.argv
    lines = Path('inputs.jsonl').read_bytes().splitlines()
    require(len(lines)==10000,'root count')
    for i,line in enumerate(lines):
        path = Path('records')/f'{i:04d}.json'
        row = json.loads(line)
        key = sha(contract.encode()+line)
        if path.exists():
            labels += len(read(path,key,row)['scores'])
            saved += 1
        elif not pilot or i<36:
            todo.append((i,path,key,row))
    print(time.ctime(),'verified',saved,'pending',len(todo),'workers 6')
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
    print(time.ctime(),'pilot' if pilot else 'full','complete' if count==len(todo) else 'paused',
          'seconds',round(time.monotonic()-start,1))


if __name__=='__main__':
    main()
