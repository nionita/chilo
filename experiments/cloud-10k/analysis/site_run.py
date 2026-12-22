"""Resumable D3 internal evaluation intervention. Run from the frozen directory."""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zlib
import chess.engine
import engine
from pipeline import encode, sha, require, verified

GATES = ('all','near','far')
CAP = 8000000
WORKERS = 6


def decode(key):
    out = []
    for radix in (2,2,2,3,5,6,2,128):
        key,v = divmod(key,radix)
        out.append(v)
    return (key,*reversed(out))


def search(job,gate):
    r = job['root']
    depth = max(job['depths'])
    request = '\n'.join([f'3 {depth} {CAP} 0 0 - 0 0',r['start_fen'],r['fen'],' '.join(r['history']),''])
    proc = subprocess.run(['./probe','weights.bin','250','300','0','501','752','0','5','3'],
                          input=request,text=True,capture_output=True,check=True,timeout=300,
                          env=dict(os.environ,SITE_GATE=str(gate)))
    lines = proc.stdout.splitlines()
    result = lines.pop().split()
    partial = lines.pop().split()
    trace = []
    for line in lines:
        d,n,u,s = line.split()
        require(int(d)==len(trace)+1 and (not trace or int(n)>trace[-1][0]),r['id'])
        trace.append([int(n),u,int(s)])
    if not gate:
        require(trace==job['trace'],'replay mismatch '+r['id'])
    counts = [list(map(int,t.split())) for t in proc.stderr.splitlines()]
    cuts = 0
    for key,count in counts:
        iteration,ply,neg,e,g,p,m,c,cut = decode(key)
        require(0<iteration<=depth and 0<ply<128 and count>0 and
                cut==(gate==0 or (gate==1)==(e<3)),r['id'])
        cuts += count*cut
    require(result[0]=='result' and partial[0]=='partial' and cuts==int(result[10])
            and trace[-1][0]==int(result[5]) and int(result[4])<=CAP
            and (len(trace)==depth or int(result[4])==CAP),r['id'])
    return dict(trace=trace,counts=counts,nodes=int(result[4]),short=len(trace)<depth)


def judge(root,moves,budget):
    board = chess.Board(root['start_fen'])
    for u in root['history']:
        board.push_uci(u)
    require(board.fen(en_passant='fen')==root['fen'],root['id'])
    data = {}
    for u in sorted(moves):
        with engine.UciEngine(Path.cwd()/'stockfish-16',{'Threads':1,'Hash':64}) as e:
            q = engine.reference_search(e,board,board.turn,chess.engine.Limit(nodes=budget),board.parse_uci(u))
        require(q['pv'][0]==u and q['nodes']>0 and (q['cp'] is None)!=(q['mate'] is None),u)
        data[u] = q
    return data


def needed(job,lanes):
    moves = set()
    for d in job['depths']:
        choices = {job['ref'][d-1][1]}
        choices.update(q['trace'][d-1][1] for q in lanes if len(q['trace'])>=d)
        if len(choices)>1:
            moves.update(choices)
    return moves


def record(path,key,produce):
    if path.exists():
        data = json.loads(zlib.decompress(path.read_bytes()))
        check = data.pop('checksum')
        require(sha(encode(data))==check and data['key']==key,path)
        return data
    data = dict(key=key,**produce())
    tmp = path.with_suffix('.tmp')
    tmp.write_bytes(zlib.compress(encode(dict(data,checksum=sha(encode(data))))))
    tmp.replace(path)
    return data


def work(line,contract,stage):
    job = json.loads(line)
    i = job['index']
    key = sha(contract+line)
    def primary():
        lanes = [search(job,g) for g in range(3)]
        moves = needed(job,lanes)
        return dict(lanes=lanes,scores=judge(job['root'],moves-job['scores'].keys(),1000000))
    path = Path(f'records/{i:04d}.z')
    require(stage==1 or path.exists(),path)
    data = record(path,key,primary)
    short = any(q['short'] for q in data['lanes'])
    if stage==2:
        moves = needed(job,data['lanes'])
        data = record(Path(f'deep/{i:04d}.z'),sha(encode(data)),
                      lambda:dict(scores=judge(job['root'],moves,6000000)))
    return len(data['scores']),short


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seconds',type=int,required=True)
    parser.add_argument('--pilot',type=int)
    args = parser.parse_args()
    lock = open('lock','a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    start = time.monotonic()
    contract = Path('contract.json').read_bytes()
    cfg = json.loads(contract)
    for name,digest in cfg['files'].items():
        verified(Path(name),digest)
    require([sys.version,chess.__version__]==cfg['runtime'],'runtime')
    lines = Path('queue.jsonl').read_bytes().splitlines()[:args.pilot]
    print(time.ctime(),'contract',sha(contract),'roots',len(lines),'workers',WORKERS,
          'stop submitting',time.ctime(time.time()+args.seconds),flush=True)
    def stop():
        return time.monotonic()-start>=args.seconds or Path('STOP').exists()
    with ThreadPoolExecutor(WORKERS) as pool:
        for stage in ([1] if args.pilot else [1,2]):
            pending = set()
            done = sent = scores = short = 0
            since = last = time.monotonic()
            while pending or sent<len(lines):
                while len(pending)<WORKERS and sent<len(lines) and not stop():
                    pending.add(pool.submit(work,lines[sent],contract,stage))
                    sent += 1
                if not pending:
                    break
                ready,pending = wait(pending,timeout=10,return_when=FIRST_COMPLETED)
                for f in ready:
                    added,limited = f.result()
                    scores += added
                    short += limited
                    done += 1
                now = time.monotonic()
                if now-last>=30 or done in (1,len(lines)) or not pending:
                    print(time.ctime(),'stage',stage,done,'/',len(lines),'labels',scores,'short',short,
                          'elapsed s',round(now-since,1),'remaining wall min',
                          round(max(0,args.seconds-(now-start))/60,1),flush=True)
                    last = now
            if stop():
                print('Paused after complete roots. Resume with the same contract.',flush=True)
                return
    print('Pilot complete' if args.pilot else 'Both stages complete',flush=True)


if __name__=='__main__':
    main()
