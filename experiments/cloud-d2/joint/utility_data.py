from engine import *
budgets=(200000,500000,1000000)
roots=json.load(open('roots.json'))
out=Path('utility_scores')
out.mkdir(exist_ok=True)


def at(t,b):
    return str(max(int(d) for d,z in t.items() if z[0]<=b))


def rows():
    for i,root in enumerate(roots):
        f=f'{i:04}.json'
        r=json.load(open(Path('joined')/f))
        if any('10' not in a for a in r['traces'].values()):continue
        lab=json.load(open(Path('../futility-d3-20261220/labels')/f))
        assert lab['id']==root['id']==r['id']
        r['scores'].update(lab['scores'])
        for folder in (Path('extra'),out):
            if (folder/f).exists():r['scores'].update(json.load(open(folder/f)))
        t=r['traces']
        lanes={k:a for k,a in t.items() if k.startswith('d3-') or k=='300'}
        yield f,root,r,lanes


def missing(r,t):
    need=set()
    for b in budgets:
        moves={a[at(a,b)][1] for a in t.values()}|{t['300'][at(a,b)][1] for a in t.values()}
        if len(moves)>1:need.update(moves)
    return sorted(need-r['scores'].keys())


def judge(job):
    f,r,moves=job
    board=chess.Board(r['start_fen'])
    for u in r['history']:board.push_uci(u)
    assert board.fen(en_passant='fen')==r['fen']
    assert not (out/f).exists()
    with UciEngine(Path('stockfish-16').resolve(),{'Threads':1,'Hash':64}) as e:
        scores={u:[reference_search(e,board,board.turn,chess.engine.Limit(nodes=k),board.parse_uci(u)) for k in (200000,1000000)] for u in moves}
    save(out/f,scores)


if __name__=='__main__':
    jobs=[(f,root,m) for f,root,r,t in rows() if (m:=missing(r,t))]
    print(len(jobs),'roots',sum(len(m) for _,_,m in jobs),'moves')
    with ThreadPoolExecutor(6) as pool:
        for i,job in enumerate(as_completed([pool.submit(judge,j) for j in jobs]),1):
            job.result()
            if i%10==0:print(i,len(jobs))
