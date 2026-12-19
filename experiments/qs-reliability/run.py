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
files=[src,weights,old/'results.jsonl','probe','run.py','setup.py','replay.inc','instrumented_search.inc','probe.cpp','compiler.json']
contract={str(f):sha(f) for f in files}
if Path('receipt.json').exists():assert json.load(open('receipt.json'))==contract
else:Path('receipt.json').write_text(json.dumps(contract,indent=2))
digest=sha('receipt.json')
Path('records').mkdir(exist_ok=True)
def one(row):
    name=row['root'];root=roots[name];dest=Path('records')/(name+'.npz')
    if dest.exists():
        with np.load(dest) as z:
            assert str(z['digest'])==digest and len(z['x'])==len(z['mask'])
            return len(z['x'])
    obs=Path(name+'.obs');qs=Path(name+'.qs')
    data='\n'.join(['0 10 10000000 0 0 - 0 0',root['start_fen'],root['fen'],' '.join(root['history']),''])
    res=sp.check_output(['./probe',weights,'0','51','174','501','752','0','5','3'],input=data,text=True,env=dict(os.environ,OBS_FILE=str(obs),QS_FILE=str(qs)),timeout=1800)
    tag,m,sc,d,n,c,a,q,*cuts=res.splitlines()[0].split()
    assert tag=='result' and not any(map(int,cuts)) and [m,int(sc),int(d),int(n),int(c)]==[row['baseline'][k] for k in ('move','score','depth','nodes','completed_nodes')],name
    assert sha(obs)==row['sha256'],name
    arr=np.fromfile(obs,dtype='<i4,<i4,u1,u1,u1,u1')
    s=arr[(arr['f0']>=0)&(arr['f5']==1)&(arr['f2']==1)]
    mask=np.fromfile(qs,dtype='u1')
    assert np.array_equal(mask&1,s['f4']) and np.all(mask<32)
    tmp=dest.with_suffix('.part.npz')
    np.savez_compressed(tmp,digest=digest,x=s['f0'],ply=s['f3'],mask=mask)
    tmp.replace(dest)
    obs.unlink();qs.unlink()
    return len(mask)
if '--smoke' in sys.argv:
    for name in ['endgame-02','opening-01']:
        t=time.monotonic();print(name,one(next(r for r in records if r['root']==name)),time.monotonic()-t)
    sys.exit()
start=time.monotonic();total=0;initial=0
records.sort(key=lambda r:r['visits'],reverse=True)
pending=[]
for r in records:
    if (Path('records')/(r['root']+'.npz')).exists():initial+=one(r)
    else:pending.append(r)
print('Verified',94-len(pending),'roots',initial,'D1 visits')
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
        print(f"{done}/94 {jobs[job]['root']} {initial+total}/8573701 visits ETA {(time.monotonic()-start)*(8573701-initial-total)/max(1,total)/60:.1f} min")
if Path('STOP').exists():sys.exit('paused')
assert initial+total==8573701
print('All replays verified')
