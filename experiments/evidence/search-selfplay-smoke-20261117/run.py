"""Sequential nice-10 native selfplay smoke runs, with hash checks and resume."""
import fcntl,hashlib,json,os,shutil,subprocess,time
from pathlib import Path
p=Path(__file__).resolve().parent;receipt=json.loads((p/'receipt.json').read_text());root=Path(receipt['executable']).parents[3];sha=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()
lock=(root/'supervisor.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)

def verify():
 assert sha(receipt['executable'])==receipt['executable_sha256'],'executable changed'
 assert sha(receipt['weights'])==receipt['weights_sha256'],'weights changed'
 for f,h in receipt['frozen_inputs'].items():assert sha(f)==h,'input changed: '+f
 tables=Path(receipt['tables_path']);actual={f.name:sha(f) for f in sorted(tables.glob('*.rtbw'))}
 assert actual==receipt['wdl_hashes'],'table collection changed'

for run in receipt['runs']:
 if (root/'STOP').exists():print('Supervisor STOP requested',flush=True);break
 verify();label=run['id'];out=Path(run['run_dir']);resume=(out/'manifest.json').exists()
 command=['nice','-n','10',receipt['executable'],'--match-config',run['config'],'--run-dir',str(out)]
 if resume:command+=['--resume']
 print('START',label,'resume='+str(resume),flush=True)
 with (p/f'{label}-console.log').open('a') as log:
  child=subprocess.Popen(command,stdout=log,stderr=subprocess.STDOUT)
  time.sleep(.1)
  if child.poll() is None:
   priority=os.getpriority(os.PRIO_PROCESS,child.pid);assert priority==10,('unexpected nice',priority)
   (p/f'{label}-priority.json').write_text(json.dumps({'nice':priority,'pid_at_launch':child.pid})+'\n')
  previous=-1
  while child.poll() is None:
   status=out/'status.json'
   if status.exists():
    data=json.loads(status.read_text());completed=data['completed_games']
    if completed!=previous:print('PROGRESS',label,completed,'/10',flush=True);previous=completed
   time.sleep(2)
  if child.returncode:raise RuntimeError(f'{label} failed, return code {child.returncode}; see console log')
 result=json.loads((out/'status.json').read_text());assert result['completed_games']==10,(label,result)
 for name in ['manifest.json','games.jsonl','results.json','status.json']:
  shutil.copyfile(out/name,p/f'{label}-{name}')
 # Verify unchanged-run recovery from the terminal journal without replaying games.
 before=sha(out/'games.jsonl')
 subprocess.run(command if resume else command+['--resume'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=30)
 assert sha(out/'games.jsonl')==before,'terminal resume changed journal'
 print('FINISHED',label,'games='+str(result['completed_games']),'resume=verified',flush=True)
 state=root/'supervisor-state.json';temp=state.with_suffix('.tmp');temp.write_text(json.dumps({'last_finished':label,'completed_games':10})+'\n');temp.replace(state)
print('Supervisor done',flush=True)
