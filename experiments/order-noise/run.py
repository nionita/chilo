from engine import *
from concurrent.futures import wait,FIRST_COMPLETED

assert __debug__
lock=open('lock','a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
roots=json.load(open('roots.json'))
assert len(roots)==len({r['id'] for r in roots})==3200
prior=Path('../futility-d2-17-20261219')
pins={p:h for h,p in map(str.split,Path('prior.sha256').read_text().splitlines())}
contract=sha('SHA256SUMS')
seeds=(2026122001,2026122002)
for folder in ('cache','records'):
    Path(folder).mkdir(exist_ok=True)


def control(r):
    p=f"{r['split']}/{r['index']:05}.json"
    assert sha(prior/p)==pins[p]
    old=json.loads((prior/p).read_text())
    assert old['id']==r['id']
    return old


def search(r, seed, exe='./probe', depth=10):
    cap=100000000
    cmd=[exe,'weights.bin','250','51','174','501','752','0',str(seed),'3']
    req='\n'.join([f'1 {depth} {cap} 0 0 - 0 0',r['start_fen'],r['fen'],' '.join(r['history']),''])
    lines=subprocess.check_output(cmd,input=req,text=True,timeout=1800).splitlines()
    tag,u,s,h,n,c,sw,q,*cuts=lines.pop().split()
    assert tag=='result' and int(n)<=cap and (int(h)==depth or int(n)==cap)
    assert not any(map(int,cuts[1:]))
    trace={}
    for line in lines:
        d,num,m,v=line.split()
        assert int(d)==len(trace)+1
        trace[d]=[int(num),m,int(v)]
    assert trace[h]==[int(c),u,int(s)]
    return dict(trace=trace,swaps=int(sw),nodes=int(n),qnodes=int(q),cuts=int(cuts[0]))


def smoke(r):
    a=search(r,0,depth=8)
    assert a==search(r,0,'./original',8)
    ref=control(r)['ref']
    assert all(ref[d]==v for d,v in a['trace'].items())
    b,c=[search(r,s,depth=8) for s in seeds]
    assert b==search(r,seeds[0],depth=8)
    assert b['swaps'] and c['swaps'] and b!=c
    print('parity, repeatability and activation',r['id'],b['swaps'],c['swaps'])


def measure(i):
    r=roots[i]
    path=Path(f'records/{i:04}.json')
    if path.exists():
        row=json.loads(path.read_text())
        assert row['contract']==contract and row['id']==r['id']
        return row
    old=control(r)
    traces={}
    for seed in (0,*seeds):
        if not seed and '10' in old['ref']:
            traces['0']={d:v for d,v in old['ref'].items() if int(d)<=10}
            continue
        file=Path(f'cache/{i:04}-{seed}.json')
        if not file.exists():
            save(file,dict(contract=contract,id=r['id'],seed=seed,**search(r,seed)))
        lane=json.loads(file.read_text())
        assert (lane['contract'],lane['id'],lane['seed'])==(contract,r['id'],seed)
        traces[str(seed)]=lane['trace']
        if not seed:
            assert all(lane['trace'][d]==v for d,v in old['ref'].items())
    moves=set()
    for d in ('9','10'):
        options={t[d][1] for t in traces.values() if d in t}
        if len(options)>1:
            moves.update(options)
    scores={m:old['scores'][m] for m in moves if m in old['scores']}
    if moves-set(scores):
        b=chess.Board(r['start_fen'])
        for u in r['history']:b.push_uci(u)
        assert b.fen(en_passant='fen')==r['fen'] and b.ply()==old['ply']
        with UciEngine(Path('stockfish-16').resolve(),{'Threads':1,'Hash':64}) as e:
            for u in sorted(moves-set(scores)):
                scores[u]=[reference_search(e,b,b.turn,chess.engine.Limit(nodes=n),b.parse_uci(u)) for n in (200000,1000000)]
    row=dict(contract=contract,id=r['id'],split=r['split'],phase=r['phase'],ply=old['ply'],traces=traces,scores=scores)
    save(path,row)
    return row


def run():
    start=last=monotonic()
    order=sorted(range(len(roots)),key=lambda i:Path(f'records/{i:04}.json').exists(),reverse=True)
    old=len(list(Path('records').glob('*.json')))
    print('resuming',old,'of',len(order),'seeds',seeds)
    pending=set()
    i=done=0
    totals={d:[0,0,0,0] for d in ('9','10')}
    with ThreadPoolExecutor(6) as pool:
        while done<len(order):
            while len(pending)<6 and i<len(order) and not Path('STOP').exists():
                pending.add(pool.submit(measure,order[i]))
                i+=1
            if not pending:sys.exit('STOP')
            finished,pending=wait(pending,timeout=30,return_when=FIRST_COMPLETED)
            for f in finished:
                t=f.result()['traces']
                for d,z in totals.items():
                    if all(d in lane for lane in t.values()):
                        a,b,c=[t[str(k)][d][1] for k in (0,*seeds)]
                        z[0]+=1
                        z[1]+=a!=b
                        z[2]+=a!=c
                        z[3]+=b!=c
                done+=1
            now=monotonic()
            if now-last>=30 or done in (1,60,3200):
                last=now
                eta=round((now-start)*(3200-done)/(done-old)/60,1) if done>old else '?'
                print(time.ctime(),done,'/ 3200 ETA min',eta,'complete, A vs normal, B vs normal, A vs B',totals)


if '--smoke' in sys.argv:
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(smoke,[next(r for r in roots if r['phase']==p and r['split']==s)
                             for p in ('opening','middlegame','endgame') for s in ('development','validation')]))
else:
    run()
