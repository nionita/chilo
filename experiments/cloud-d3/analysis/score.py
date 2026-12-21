from engine import *
import concurrent.futures as cf
lock=open('lock','a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
roots=json.load(open('roots.json'))
for folder in ('direct','extended','refs'):Path(folder).mkdir(exist_ok=True)
def score(r,moves):
    board=chess.Board(r['start_fen'])
    for u in r['history']:board.push_uci(u)
    assert board.fen(en_passant='fen')==r['fen']
    with UciEngine(Path('stockfish-16').resolve(),{'Threads':1,'Hash':64}) as e:
        return {u:[reference_search(e,board,board.turn,chess.engine.Limit(nodes=b),board.parse_uci(u)) for b in (200000,1000000)] for u in sorted(moves)}
def process(i,phase):
    f=f'{i:04}.json'
    path=Path(phase)/f
    if path.exists():return
    r=roots[i];data=json.load(open(Path('rows')/f))
    assert data['id']==r['id']
    if phase=='direct':
        if data['missing']:save(path,score(r,data['missing']))
        return
    ref=data['budgets']['1000000']['off']
    h=data['target']
    file=Path('refs')/f
    if file.exists():ref=json.load(open(file))
    elif len(ref)<h:
        req='\n'.join([f'2 {h} 100000000 0 0 - 0 0',r['start_fen'],r['fen'],' '.join(r['history']),''])
        cmd=['./probe','weights.bin','250','300','174','501','752','0','5','3']
        lines=subprocess.check_output(cmd,input=req,text=True,timeout=1800).splitlines()
        tag,u,s,d,n,c,*_=lines.pop().split()
        t=[[int(nn),mv,int(sc)] for _,nn,mv,sc in map(str.split,lines)]
        assert tag=='result' and t[:len(ref)]==ref and t[-1]==[int(c),u,int(s)] and (len(t)==h or int(n)==100000000)
        ref=t
        save(file,ref)
    need=set()
    for b in data['budgets'].values():
        for t in b.values():
            if len(t)<=len(ref):
                opts={t[-1][1],ref[len(t)-1][1],b['off'][-1][1]}
                if len(opts)>1:need.update(opts)
    known=data['scores']
    if data['missing']:known.update(json.load(open(Path('direct')/f)))
    missing=need-known.keys()
    save(path,dict(depth=len(ref),scores=score(r,missing) if missing else {}))
for phase in ('direct','extended'):
    start=last=monotonic()
    with cf.ThreadPoolExecutor(6) as pool:
        jobs={pool.submit(process,i,phase):i for i in range(len(roots))}
        for j,future in enumerate(cf.as_completed(jobs),1):
            try:future.result()
            except Exception:
                print('failed',phase,jobs[future]);raise
            now=monotonic()
            if now-last>=30 or j==3200:
                print(phase,j,'/3200 ETA min',round((now-start)*(3200-j)/j/60,1));last=now
