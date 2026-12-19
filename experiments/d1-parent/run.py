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
prior=here.parent/'futility-qs-reliability-20261219'
hashes={l.split()[1]:l.split()[0] for l in (prior/'results.sha256').read_text().splitlines()}
files=[prior/'results.sha256',src,weights,old/'results.jsonl','probe','run.py','setup.py','rank.inc','instrumented_search.inc','probe.cpp','compiler.json']
contract={str(f):sha(f) for f in files}
if Path('receipt.json').exists():assert json.load(open('receipt.json'))==contract
else:Path('receipt.json').write_text(json.dumps(contract,indent=2))
digest=sha('receipt.json')
Path('records').mkdir(exist_ok=True)
def one(row):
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
        return np.fromfile(qs,dtype='<i4').reshape(-1,2)
    picks.write_text('')
    v=execute()
    qfile='records/'+name+'.npz'
    assert sha(prior/qfile)==hashes[qfile]
    with np.load(prior/qfile) as z:
        x,ply,m=z['x'],z['ply'],z['mask']
    assert len(v)==len(m)
    unique,idx,inverse=np.unique(v[:,0],return_index=True,return_inverse=True)
    assert (x[idx][inverse]==x).all()
    rng=np.random.default_rng(int(sha(old/(name+'.bin'))[:16],16)^20261220)
    # Uniform Bernoulli sample of whole parent visits, independent of scores.
    random_ids=set(unique[rng.random(len(unique))<1/300].tolist())
    original=(x>=250)&((m&1)>0)
    emerging=(x>=250)&((m&1)==0)&((m&16)>0)
    targets=np.flatnonzero(original|(emerging&(rng.random(len(m))<.10)))
    chosen=sorted(random_ids|set(v[targets,0].tolist()))
    picks.write_text(' '.join(map(str,chosen)))
    if chosen:assert np.array_equal(execute(),v)
    lines=iter(ranks.read_text().splitlines())
    parents=[]
    for parent in chosen:
        tag,num,p,alpha,e,count,null,fen=next(lines).split(' ',7)
        assert tag=='P' and int(num)==parent
        moves=[]
        for i in range(int(count)):
            move,cut,*scores=next(lines).split()
            assert len(scores)==4
            moves.append([move,int(cut),*map(int,scores)])
        assert len({a[0] for a in moves})==len(moves) and not moves[0][1]
        rows=np.flatnonzero(v[:,0]==parent)
        assert all(moves[v[i,1]][1] and x[i]==int(alpha)-int(e) and int(p)==ply[i] for i in rows)
        parents.append(dict(number=parent,fen=fen,ply=int(p),null=int(null),alpha=int(alpha),gap=int(alpha)-int(e),
            random=parent in random_ids,moves=moves,visited=[[int(v[i,1]),int(m[i])] for i in rows],
            targeted=[int(v[i,1]) for i in targets if v[i,0]==parent]))
    assert next(lines,None) is None
    data=dict(id=name,digest=digest,visits=len(x),population=len(unique),high=int((x[idx]>=250).sum()),
              original=int(original.sum()),emerging=int(emerging.sum()),parents=parents)
    tmp=dest.with_suffix('.tmp');tmp.write_text(json.dumps(data));tmp.replace(dest)
    for f in [obs,qs,picks,ranks]:f.unlink()
    return len(parents)
if '--smoke' in sys.argv:
    for name in ['endgame-02','opening-01']:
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
