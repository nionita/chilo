from pathlib import Path
import numpy as np
import subprocess as sp,sys,os,hashlib,time,json,fcntl,concurrent.futures as cf
here=Path(__file__).resolve().parent
os.chdir(here)
lock=open('lock','a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
old=here.parent/'futility-local-risk-100-20261217'
src=here.parent/'futility-random-propagation-100-20261217'/'results.jsonl'
weights=here.parent/'g4-1450-900-12/frozen/g4-1450-900-12.bin'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
records=json.load(open('roots.json'))['records']
roots={r['root']:r['history'] for r in records}
assert len(roots)==len(records)==394
gaps=[250,51,174,501,752]
files=['roots.json','select_roots.py',weights,old/'results.jsonl','probe','run.py','setup.py','warm.inc','instrumented_search.inc','probe.cpp','compiler.json']
contract={str(f):sha(f) for f in files}
if Path('receipt.json').exists():assert json.load(open('receipt.json'))==contract
else:Path('receipt.json').write_text(json.dumps(contract,indent=2))
digest=sha('receipt.json')
Path('records').mkdir(exist_ok=True)
def one(row):
    start=time.monotonic()
    name=row['root'];root=roots[name];dest=Path('records')/(name+'.json')
    if dest.exists():
        r=json.load(open(dest));assert r['id']==name and r['digest']==digest
        return len(r['parents'])
    obs=Path(name+'.obs');qs=Path(name+'.qs')
    ranks=Path(name+'.ranks');picks=Path(name+'.picks')
    def execute():
        data='\n'.join(['0 10 10000000 0 0 - 0 0',root['start_fen'],root['fen'],' '.join(root['history']),''])
        res=sp.check_output(['./probe',weights,'0','51','174','501','752','0','5','3'],input=data,text=True,env=dict(os.environ,OBS_FILE=str(obs),QS_FILE=str(qs),PICKS=str(picks),RANKS=str(ranks)),timeout=1800)
        tag,m,sc,d,n,c,a,q,*cuts=res.splitlines()[0].split()
        assert tag=='result' and not any(map(int,cuts)) and [m,int(sc),int(d),int(n),int(c)]==[row['baseline'][k] for k in ('move','score','depth','nodes','completed_nodes')],name
        if row['sha256']:assert sha(obs)==row['sha256'],name
        return np.fromfile(qs,dtype='<i4').reshape(-1,5)
    picks.write_text('')
    v=execute()
    stream=sha(obs)
    arr=np.fromfile(obs,dtype='<i4,<i4,u1,u1,u1,u1')
    finite=arr[(arr['f0']>=0)&(arr['f5']==1)]
    rng=np.random.default_rng(int(stream[:16],16)^20261220)
    population=[];sample={}
    for d,g in enumerate(gaps,1):
        ids=np.flatnonzero((v[:,0]==d)&(v[:,3]>0))
        sites=finite[finite['f2']==d]
        assert v[ids,3].sum()==len(sites)
        assert np.sum(v[ids,4]==2)==sites['f4'].sum()
        for high in (0,1):
            for raised in (0,1):
                cell=ids[((v[ids,2]>=g)==high)&((v[ids,4]==2)==raised)]
                n=len(cell);take=min(12,n)
                population.append([d,high,raised,n,take])
                for k in rng.choice(cell,take,replace=False):
                    sample[int(k)+1]=(n,take)
    picks.write_text(' '.join(map(str,sorted(sample))))
    assert np.array_equal(execute(),v) and sha(obs)==stream
    parents=[]
    for line in ranks.read_text().splitlines():
        num,d,ply,a,e,count,*tests=map(int,line.split())
        n,take=sample.pop(num)
        assert list(v[num-1,:3])==[d,ply,a-e] and len(tests)==18
        kinds=tests[::3]
        assert kinds[0]==v[num-1,4] and all(x in [0,1,2] for x in kinds) and max(kinds[1::2])<=1
        # Both, masked only (gain), neither, or unmasked only (loss).
        outcomes=[(1 if u else 0) if bool(u)==bool(t) else (2 if u else 3) for u,t in zip(kinds[::2],kinds[1::2])]
        parents.append(dict(parent=num,d=d,ply=ply,gap=a-e,alpha=a,moves=count,n=n,take=take,
                            warm=int(v[num-1,4]),outcomes=outcomes,kinds=kinds,nodes=tests[1::3],lmr=tests[2::3]))
    assert not sample
    if row['sample']=='bridge':
        bridge=json.load(open('../futility-parent-five-20261220/records/'+name+'.json'))
        assert bridge['population']==population and len(bridge['parents'])==len(parents)
        for u,t in zip(parents,bridge['parents']):
            assert all(u[k]==t[k] for k in ('parent','gap','alpha','d','ply','warm','moves','take','n'))
            u['cold']=t['outcomes']
    data=dict(sample=row['sample'],stream=stream,id=name,digest=digest,population=population,parents=parents,seconds=time.monotonic()-start)
    tmp=dest.with_suffix('.tmp');tmp.write_text(json.dumps(data));tmp.replace(dest)
    for f in [obs,qs,picks,ranks]:f.unlink()
    return len(parents)
if '--pilot' in sys.argv:
    for name in ['endgame-02','opening-01','middlegame-01',next(r['root'] for r in records if r['sample']=='expansion')]:
        t=time.monotonic();print(name,one(next(r for r in records if r['root']==name)),time.monotonic()-t)
    sys.exit()
start=time.monotonic();total=0;initial=0
records.sort(key=lambda r:(r['sample']=='expansion',r['baseline']['nodes']))
pending=[]
for r in records:
    if (Path('records')/(r['root']+'.json')).exists():initial+=one(r)
    else:pending.append(r)
print('Verified',394-len(pending),'roots',initial,'parents')
def task(r):
    if Path('STOP').exists():return None
    return one(r)
with cf.ThreadPoolExecutor(6) as pool:
    jobs={pool.submit(task,r):r for r in pending}
    done=394-len(pending)
    for job in cf.as_completed(jobs):
        try:v=job.result()
        except Exception:
            Path('STOP').touch()
            raise
        if v is None:continue
        done+=1;total+=v
        print(f"{done}/394 {jobs[job]['root']} {initial+total} parents ETA {(time.monotonic()-start)*(394-done)/max(1,done-(394-len(pending)))/60:.1f} min")
if Path('STOP').exists():sys.exit('paused')
assert done==394
print('All replays verified')
