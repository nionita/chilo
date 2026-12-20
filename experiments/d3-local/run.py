"""One fixed-depth D3 lane at a time. Stop scheduling at the wall deadline."""
from engine import *
from concurrent.futures import FIRST_COMPLETED,wait

assert __debug__
lock=open('lock','a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
roots=json.load(open('roots.json'))
assert len(roots)==len({r['id'] for r in roots})==3200
contract=sha('SHA256SUMS')
margins=[174,0,500,300,1000,75,750,400,225,600,125,1400,350,50,900,450,2000,250]
prior=Path('../futility-d2-17-20261219')
noise=Path('../futility-noise-20261220')


def pins(file):
    return {p:h for h,p in map(str.split,Path(file).read_text().splitlines())}


oldhash=pins('prior.sha256')
noisehash=pins('noise.sha256')


def search(r,m,depth=10,exe='./probe'):
    fp=2 if m is None else 3
    cmd=[exe,'weights.bin','250','300',str(174 if m is None else m),'501','752','0','5','3']
    cap=100000000
    req='\n'.join([f'{fp} {depth} {cap} 0 0 - 0 0',r['start_fen'],r['fen'],' '.join(r['history']),''])
    lines=subprocess.check_output(cmd,input=req,text=True,timeout=1800).splitlines()
    tag,u,s,h,n,c,_,q,*cuts=lines.pop().split()
    assert tag=='result' and int(n)<=cap and (int(h)==depth or int(n)==cap)
    assert len(cuts)==5 and not any(map(int,cuts[fp:]))
    trace={}
    for line in lines:
        d,num,mv,v=line.split()
        assert int(d)==len(trace)+1
        trace[d]=[int(num),mv,int(v)]
    assert trace[h]==[int(c),u,int(s)]
    return dict(trace=trace,nodes=int(n),qnodes=int(q),cuts=list(map(int,cuts)),capped=int(h)<depth)


def smoke(r):
    a=search(r,None,8)
    assert a==search(r,None,8,'./original')
    b=search(r,174,8)
    assert b['cuts'][2]>0 and b==search(r,174,8)
    print('control parity, activation and repeatability',r['id'],b['cuts'][2])


def measure(i,m):
    r=roots[i]
    file=Path(f'records/{m}/{i:04}.json')
    if file.exists():
        row=json.loads(file.read_text())
        assert (row['contract'],row['id'],row['margin'])==(contract,r['id'],m)
        return row
    lane=search(r,m)
    path=Path(f'labels/{i:04}.json')
    if path.exists():
        data=json.loads(path.read_text())
        assert (data['contract'],data['id'])==(contract,r['id'])
    else:
        p=f"{r['split']}/{r['index']:05}.json"
        q=f'records/{i:04}.json'
        assert sha(prior/p)==oldhash[p] and sha(noise/q)==noisehash[q]
        old=json.loads((prior/p).read_text())
        other=json.loads((noise/q).read_text())
        assert r['id']==old['id']==other['id']
        data=dict(id=r['id'],contract=contract,ply=old['ply'],scores=old['scores']|other['scores'])
    missing={t[1] for d,t in lane['trace'].items() if d in ('9','10')}-data['scores'].keys()
    if missing:
        b=chess.Board(r['start_fen'])
        for u in r['history']:b.push_uci(u)
        assert b.fen(en_passant='fen')==r['fen'] and b.ply()==data['ply']
        with UciEngine(Path('stockfish-16').resolve(),{'Threads':1,'Hash':64}) as e:
            for u in sorted(missing):
                data['scores'][u]=[reference_search(e,b,b.turn,chess.engine.Limit(nodes=n),b.parse_uci(u)) for n in (200000,1000000)]
    if missing or not path.exists():save(path,data)
    row=dict(id=r['id'],contract=contract,margin=m,**lane)
    save(file,row)
    return row


def run():
    deadline=float(os.environ['END_TIME'])
    Path('labels').mkdir(exist_ok=True)
    for m in margins:
        folder=Path(f'records/{m}')
        folder.mkdir(parents=True,exist_ok=True)
        existing=len(list(folder.glob('*.json')))
        print(time.ctime(),'D3',m,'already saved',existing)
        order=sorted(range(len(roots)),key=lambda i:(folder/f'{i:04}.json').exists(),reverse=True)
        start=last=time.monotonic()
        done=i=caps=0
        pending=set()
        with ThreadPoolExecutor(6) as pool:
            while done<len(order):
                while i<len(order) and len(pending)<6 and time.time()<deadline and not Path('STOP').exists():
                    pending.add(pool.submit(measure,order[i],m))
                    i+=1
                if not pending:
                    print(time.ctime(),'paused, D3',m,done,'saved')
                    return
                finished,pending=wait(pending,timeout=30,return_when=FIRST_COMPLETED)
                for f in finished:
                    caps+=int(f.result()['capped'])
                    done+=1
                now=time.monotonic()
                if now-last>=30 or done in (1,60,len(order)):
                    eta=round((now-start)*(len(order)-done)/(done-existing)/60,1) if done>existing else '?'
                    print(time.ctime(),'D3',m,done,'/',len(order),'capped',caps,'lane ETA minutes',eta)
                    last=now
        print('complete D3',m,'seconds',round(time.monotonic()-start))
    print('all lanes complete')


if '--smoke' in sys.argv:
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(smoke,[next(r for r in roots if r['phase']==p and r['split']==s)
                             for p in ('opening','middlegame','endgame') for s in ('development','validation')]))
else:
    run()
