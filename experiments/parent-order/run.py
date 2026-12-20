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
prior=here.parent/'futility-warm-20261220'
hashes={l.split()[1]:l.split()[0] for l in (prior/'results.sha256').read_text().splitlines()}
files=['roots.json',prior/'results.sha256',weights,old/'results.jsonl','probe','run.py','setup.py','instrumented_search.inc','probe.cpp','compiler.json']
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
        return np.fromfile(qs,dtype='<i4').reshape(-1,7)
    assert sha(prior/dest)==hashes[str(dest)]
    prev=json.load(open(prior/dest))
    sample={p['parent']:p for p in prev['parents']}
    picks.write_text(' '.join(map(str,sorted(sample))))
    v=execute()
    assert sha(obs)==prev['stream']
    census=[]
    for d,g in enumerate(gaps,1):
        for high in (0,1):
            for tt in (0,1):
                cell=v[(v[:,0]==d)&((v[:,2]>=g)==high)&(v[:,6]==tt)]
                census.append([d,high,tt,len(cell),int(sum(cell[:,4]>0)),int(sum(cell[:,5]==1)),int(sum(cell[:,4]==2)),int(sum((cell[:,4]==2)&(cell[:,3]==1)))])
    parents=[]
    for line in ranks.read_text().splitlines():
        num,d,ply,a,e,count,ne,first,random_index,*tests=map(int,line.split())
        p=sample.pop(num)
        assert [d,ply,a,a-e,count]==[p[k] for k in ('d','ply','alpha','gap','moves')]
        assert len(tests)==24 and 0<=random_index<ne
        kinds=tests[::3];nodes=tests[1::3];lmr=tests[2::3]
        for j,k in enumerate([0,1,4,5]):
            for prev_key,new in [('kinds',kinds),('nodes',nodes),('lmr',lmr)]:
                assert new[k]==p[prev_key][k],(name,num,prev_key,k)
        if random_index==0:assert tests[6:9]==tests[9:12] and tests[18:21]==tests[21:24]
        parents.append(dict(parent=num,d=d,gap=a-e,n=p['n'],take=p['take'],ply=ply,ne=ne,first=first,
                            tt=int(v[num-1,6]),random_index=random_index,kinds=kinds,nodes=nodes,lmr=lmr))
    assert not sample
    data=dict(sample=row['sample'],id=name,digest=digest,census=census,parents=parents,seconds=time.monotonic()-start)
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
