from pathlib import Path
import subprocess,json,hashlib,time,os,sys
r=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
contract={'reference':'89d62c589687dba7b41e71e080da1b0c53010dc2','candidate':'6e4071d0e94fe51fd95618578fa6572ec4284f63','depth':7,'roots':1000,'passes':4,'seed':20261116,'cpu':2,'profiles':['default','logquiet'],'architectures':['avx2','scalar'],'order':['reference,candidate','candidate,reference','reference,candidate','candidate,reference'],'tt_entries':1048576,'reset':'clearSearchCaches, untimed TT resize, resetDrawHistory each root','warmup':'depth5 startpos per process; excluded','timer':'steady_clock nanoseconds around searchBestMove only','governor':Path('/sys/devices/system/cpu/cpu2/cpufreq/scaling_governor').read_text().strip(),'compiler':subprocess.check_output(['g++','--version'],text=True).splitlines()[0],'hashes':{str(p.relative_to(r)):sha(p) for p in [r/'harness.cpp',r/'roots.fen',r/'roots.json',r/'weights.bin',r/'stat-fields.json',r/'run.py']+[r/(s+'-'+a) for s in ['reference','candidate'] for a in ['avx2','scalar']]}}
cp=r/'contract.json'
if cp.exists():
 if json.loads(cp.read_text())!=contract:raise RuntimeError('contract changed')
else: cp.write_text(json.dumps(contract,indent=2)+'\n')
start=time.monotonic();expected={};(r/'raw').mkdir(exist_ok=True)
for arch in contract['architectures']:
 for profile in contract['profiles']:
  for repeat in range(4):
   order=['reference','candidate'] if repeat%2==0 else ['candidate','reference']
   for side in order:
    path=r/'raw'/f'{arch}-{profile}-p{repeat}-{side}.jsonl'
    records=[]
    if path.exists():
     records=[json.loads(l) for l in path.read_text().splitlines()]
     if len(records)!=1000:raise RuntimeError(f'Incomplete saved job {path}; preserve and explicitly restart in fresh path')
    else:
     cmd=['taskset','-c','2',str(r/(side+'-'+arch)),str(r/'weights.bin'),str(r/'roots.fen'),'7',profile]
     print('START',path.name,flush=True)
     with path.open('x') as f,(path.with_suffix('.stderr')).open('x') as err:
      p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=err,text=True)
      try:
       for line in p.stdout:
        row=json.loads(line);records.append(row);f.write(line);f.flush()
        if len(records)%100==0:print(path.name,len(records),'/1000 elapsed',round(time.monotonic()-start),flush=True)
       if p.wait()!=0 or len(records)!=1000:raise RuntimeError(f'Failed {path}: rc={p.returncode}, rows={len(records)}')
      finally:
       if p.poll() is None:p.kill();p.wait()
    for row in records:
     key=(profile,row['index']);semantic={k:v for k,v in row.items() if k!='ns'}
     if key in expected and expected[key]!=semantic:
      (r/'mismatch.json').write_text(json.dumps({'job':path.name,'expected':expected[key],'actual':semantic},indent=2));raise RuntimeError('Search equivalence mismatch; stopped')
     expected[key]=semantic
    print('DONE',path.name,'search_seconds',round(sum(x['ns'] for x in records)/1e9,3),flush=True)
(r/'complete.json').write_text(json.dumps({'elapsed_seconds':time.monotonic()-start,'equivalence':'all records identical except timing within each profile, including across architectures'},indent=2))
