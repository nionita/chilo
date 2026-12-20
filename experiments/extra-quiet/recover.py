from engine import *
from concurrent.futures import wait,FIRST_COMPLETED
assert __debug__
lock=open('lock','a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
original=sha('SHA256SUMS')
contract=sha('recovery.sha256')
cache=Path('lane-cache');cache.mkdir(exist_ok=True)
roots=json.load(open('roots.json'))['roots']
assert len(roots)==600
dev=[];val=[]
for phase in ('opening','middlegame','endgame'):
    rows=[r for r in roots if r['phase']==phase]
    assert len(rows)==200
    dev.extend(rows[:50]);val.extend(rows[50:])
def search(r,d,m,extra,exe='./probe'):
    cmd=[exe,'weights.bin',str(m if d==1 else 250),str(m if d==2 else 51),'174','501','752','0',str(d if extra else 0),'3']
    def call(depth,n):
        req='\n'.join([f'{d} {depth} {n} 0 0 - 0 0',r['start_fen'],r['fen'],' '.join(r['history']),''])
        out=subprocess.check_output(cmd,input=req,text=True,timeout=900).splitlines()
        tag,u,s,h,total,c,_,_,*cuts=out.pop().split()
        assert tag=='result' and int(total)<=n and not any(map(int,cuts[d:]))
        t={int(a):[int(b),v,int(z)] for a,b,v,z in map(str.split,out)}
        assert t[int(h)]==[int(c),u,int(s)]
        return t,[int(h),int(total),u,int(s),int(c),int(cuts[d-1])]
    t,fixed=call(64,500000)
    if 10 not in t:
        t,last=call(10,100000000)
        if 10 not in t:
            assert last[1]==100000000 and last[0]<10, (r['id'],last)
            print('depth cap',r['id'],d,m,extra,last)
            return dict(depth10=None,fixed=fixed,capped=last)
    return dict(depth10=t[10],fixed=fixed)
targets={1:250,2:300}
if '--smoke' in sys.argv:
    for d,m in targets.items():
        a=search(dev[0],d,m,False)
        assert a==search(dev[0],d,m,False,'./original')
        print('parity',d,a,search(dev[0],d,m,True))
    sys.exit()
grid={d:[m+i for i in [0,25,50,75,100,150,225,350,550]] for d,m in targets.items()}
def measure(stage,r,controls):
    path=Path(stage)/(r['id']+'.json')
    if path.exists():
        row=json.load(open(path))
        assert (row['contract']==contract or (stage=='development' and row['contract']==original)) and row['id']==r['id'] and row['controls']=={str(d):v for d,v in controls.items()}
        return row
    jobs=[]
    for d,m in targets.items():
        jobs.append((f'{d}+',d,m,True))
        jobs.extend((f'{d}-{k}',d,k,False) for k in controls[d])
    def lane(job):
        key,d,m,extra=job
        f=cache/(r['id']+'_'+key+'.json')
        if not f.exists():
            save(f,dict(contract=contract,result=search(r,d,m,extra)))
        data=json.load(open(f))
        assert data['contract']==contract
        return key,data['result']
    if stage=='development':
        with ThreadPoolExecutor(5) as workers:
            lanes=dict(workers.map(lane,jobs))
    else:
        lanes=dict(map(lane,jobs))
    scores={}
    if stage=='validation':
        board=chess.Board(r['start_fen'])
        for u in r['history']:board.push_uci(u)
        moves={x[k][j] for x in lanes.values() for k,j in [('fixed',2),('depth10',1)] if x[k] is not None}
        if len(moves)>1:
            with UciEngine(Path('stockfish-16').resolve(),{'Threads':1,'Hash':64}) as e:
                for u in sorted(moves):
                    scores[u]=[reference_search(e,board,board.turn,chess.engine.Limit(nodes=b),board.parse_uci(u)) for b in (200000,1000000)]
    row=dict(contract=contract,id=r['id'],controls=controls,lanes=lanes,scores=scores,ply=r['ply'])
    save(path,row)
    return row
def stage(name,rows,controls):
    Path(name).mkdir(exist_ok=True)
    start=last=monotonic()
    out=[];todo=set();i=0
    print(name,len(rows),controls)
    with ThreadPoolExecutor(1 if name=='development' else 6) as pool:
        while todo or i<len(rows):
            while i<len(rows) and len(todo)<6 and not Path('STOP').exists():
                todo.add(pool.submit(measure,name,rows[i],controls));i+=1
            if not todo:sys.exit('STOP')
            done,todo=wait(todo,timeout=20,return_when=FIRST_COMPLETED)
            out.extend(f.result() for f in done)
            if monotonic()-last>20 or len(out)==len(rows) or len(out)==1:
                last=monotonic()
                print(name,len(out),'/',len(rows),'elapsed',round(last-start),'s ETA',round((last-start)*(len(rows)-len(out))/max(1,len(out))/60,1),'min')
    return out
rows=stage('development',dev,grid)
for r in rows:
    if any(v['depth10'] is None for v in r['lanes'].values()):
        print('incomplete depth10, omit paired calibration only',r['id'])
rows=[r for r in rows if all(v['depth10'] is not None for v in r['lanes'].values())]
print('paired cost sample',len(rows))
assert rows
controls={}
for d,m in targets.items():
    def cost(k):return sum(r['lanes'][k]['depth10'][0] for r in rows)
    target=cost(f'{d}+')
    ratios={k:cost(f'{d}-{k}')/target for k in grid[d]}
    chosen=min(ratios,key=lambda k:abs(ratios[k]-1))
    print(d,ratios,'selected',chosen)
    controls[d]=sorted({m,chosen})
save(Path('selection.json'),controls)
stage('validation',val,controls)
