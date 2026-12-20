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
roots={r['root']['id']:r['root'] for r in map(json.loads,src.read_text().splitlines())}
records=[r for r in map(json.loads,(old/'results.jsonl').read_text().splitlines()) if r['baseline']['depth']==10]
assert len(records)==len({r['root'] for r in records})==94
gaps=[250,51,174,501,752]
files=[src,weights,old/'results.jsonl','probe','run.py','setup.py','rank.inc','instrumented_search.inc','probe.cpp','compiler.json']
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
        assert sha(obs)==row['sha256'],name
        return np.fromfile(qs,dtype='<i4').reshape(-1,5)
    picks.write_text('')
    v=execute()
    arr=np.fromfile(obs,dtype='<i4,<i4,u1,u1,u1,u1')
    finite=arr[(arr['f0']>=0)&(arr['f5']==1)]
    rng=np.random.default_rng(int(row['sha256'][:16],16)^20261220)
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
    assert np.array_equal(execute(),v)
    parents=[]
    for line in ranks.read_text().splitlines():
        num,d,ply,a,e,count,*tests=map(int,line.split())
        n,take=sample.pop(num)
        assert list(v[num-1,:3])==[d,ply,a-e] and len(tests)==9
        outcomes=tests[::3];tried=tests[1::3]
        assert all(z in (0,1,2) and 1<=t<=count and (z or t==count) for z,t in zip(outcomes,tried))
        parents.append(dict(parent=num,d=d,ply=ply,gap=a-e,alpha=a,moves=count,n=n,take=take,
                            warm=int(v[num-1,4]),outcomes=outcomes,tried=tried,nodes=tests[2::3]))
    assert not sample
    data=dict(id=name,digest=digest,population=population,parents=parents,seconds=time.monotonic()-start)
    tmp=dest.with_suffix('.tmp');tmp.write_text(json.dumps(data));tmp.replace(dest)
    for f in [obs,qs,picks,ranks]:f.unlink()
    return len(parents)
if '--pilot' in sys.argv:
    for name in ['endgame-02','opening-01','middlegame-01']:
        t=time.monotonic();print(name,one(next(r for r in records if r['root']==name)),time.monotonic()-t)
    sys.exit()
start=time.monotonic();total=0;initial=0
records.sort(key=lambda r:r['visits'],reverse=True)
pending=[]
for r in records:
    if (Path('records')/(r['root']+'.json')).exists():initial+=one(r)
    else:pending.append(r)
print('Verified',94-len(pending),'roots',initial,'parents')
def task(r):
    if Path('STOP').exists():return None
    return one(r)
with cf.ThreadPoolExecutor(2) as pool:
    jobs={pool.submit(task,r):r for r in pending}
    done=94-len(pending)
    for job in cf.as_completed(jobs):
        try:v=job.result()
        except Exception:
            Path('STOP').touch()
            raise
        if v is None:continue
        done+=1;total+=v
        print(f"{done}/94 {jobs[job]['root']} {initial+total} parents ETA {(time.monotonic()-start)*(94-done)/max(1,done-(94-len(pending)))/60:.1f} min")
if Path('STOP').exists():sys.exit('paused')
assert done==94
print('All replays verified')
