#!/usr/bin/env python3
"""Sequential, fingerprinted fixed-depth node-sum pilot (Linux, standard library)."""
import argparse
import collections
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import signal
import subprocess
import tempfile
import time

INFO = re.compile(r'^info depth (\d+) score (cp|mate) (-?\d+) nodes (\d+)')
NMP = re.compile(r'\b(null_try|null_cut)\s+(\d+)')
STOP_REQUESTED = False


def canonical(value): return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
def digest(value): return hashlib.sha256(canonical(value)).hexdigest()
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return h.hexdigest()
def atomic(path,value):
    temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(json.dumps(value,indent=2)+'\n')
    temp.replace(path)


def parent_death_signal():
    """Linux child watchdog: no orphan search/compiler after supervisor death."""
    libc=ctypes.CDLL(None,use_errno=True)
    if libc.prctl(1,signal.SIGKILL)!=0:raise OSError(ctypes.get_errno(),'prctl')
    if os.getppid()==1:os.kill(os.getpid(),signal.SIGKILL)


def search(engine,weights,fen,depth,node_cap,timeout,watch_parent=False):
    start=time.monotonic()
    last=None
    status='engine_error'
    bestmove=None
    with tempfile.TemporaryFile() as err:
        p=subprocess.Popen([str(engine),'--weights',str(weights)],stdin=subprocess.PIPE,
                           stdout=subprocess.PIPE,stderr=err,
                           preexec_fn=parent_death_signal if watch_parent else None)
        try:
            p.stdin.write(f'uci\nisready\nposition fen {fen}\ngo depth {depth} nodes {node_cap}\n'.encode())
            p.stdin.flush()
            buffer=b''
            with selectors.DefaultSelector() as sel:
                sel.register(p.stdout,selectors.EVENT_READ)
                done=False
                while not done:
                    remaining=timeout-(time.monotonic()-start)
                    if remaining<=0:status='timeout';break
                    if not sel.select(min(remaining,1)):continue
                    chunk=os.read(p.stdout.fileno(),65536)
                    if not chunk:break
                    buffer+=chunk
                    while b'\n' in buffer:
                        raw,buffer=buffer.split(b'\n',1)
                        line=raw.decode(errors='replace').strip()
                        m=INFO.match(line)
                        if m:
                            last={'depth':int(m[1]),'score_kind':m[2],'score':int(m[3]),'nodes':int(m[4])}
                            last.update({k:int(v) for k,v in NMP.findall(line)})
                        if line.startswith('bestmove '):
                            bestmove=line.split()[1]
                            status='complete' if last and last['depth']==depth else 'incomplete_depth'
                            done=True
                            break
            if p.poll() is None and status in ('complete','incomplete_depth'):
                p.stdin.write(b'quit\n');p.stdin.flush()
                p.wait(timeout=5)
            if p.poll() is not None and p.returncode!=0:status='engine_error'
        except (BrokenPipeError,subprocess.TimeoutExpired) as e:
            status='engine_error'
        finally:
            if p.poll() is None:p.kill()
            p.communicate()
        err.seek(0)
        stderr=err.read(8192).decode(errors='replace')
    return {'status':status,'last_iteration':last,'bestmove':bestmove,
            'elapsed_s':time.monotonic()-start,'stderr':stderr}


def recover(path):
    if not path.exists():return []
    result=[]
    valid_bytes=0
    with path.open('rb') as f:
        for line in f:
            if not line.endswith(b'\n'):break # only an uncommitted final tail may be discarded
            envelope=json.loads(line)
            record=envelope['record']
            if envelope['sha256']!=digest(record) or record['index']!=len(result):
                raise ValueError('corrupt/noncontiguous journal')
            result.append(record)
            valid_bytes+=len(line)
    if path.stat().st_size!=valid_bytes:
        with path.open('r+b') as f:f.truncate(valid_bytes)
    return result


def summarize(records,config,positions):
    cells={}
    for r in records:cells.setdefault((r['depth'],r['candidate']),[]).append(r)
    rows=[]
    for (d,c),rs in cells.items():
        complete=[r for r in rs if r['status']=='complete']
        valid=len(complete)==positions and len(rs)==positions
        rows.append({'depth':d,'candidate':c,'positions':positions,'completed':len(complete),
                     'counts':dict(collections.Counter(r['status'] for r in rs)),
                     'objective_valid':valid,
                     'total_nodes':sum(r['last_iteration']['nodes'] for r in complete) if valid else None,
                     'elapsed_s':sum(r['elapsed_s'] for r in rs)})
    return {'schema':'chilo.nmp_depth_pilot_results.v1','cells':rows,
            'records':len(records),'expected_records':len(config['depths'])*len(config['candidates'])*positions}


def run(config_path,run_dir,resume=False,dry=False):
    config=json.loads(config_path.read_text())
    if config['schema']!='chilo.nmp_depth_pilot.v1':raise ValueError('unsupported config')
    root=config_path.parent
    fens_path=(root/config['input']).resolve()
    weights=(root/config['weights']).resolve()
    fens=[s.strip() for s in fens_path.read_text().splitlines() if s.strip()]
    if not fens or any(len(f.split())!=6 for f in fens):raise ValueError('full nonempty FEN corpus required')
    depths=config['depths']
    if not depths or any(type(d)!=int or not 1<=d<64 for d in depths) or len(set(depths))!=len(depths):
        raise ValueError('invalid depths')
    if type(config['node_cap'])!=int or config['node_cap']<1 or config['timeout_s']<=0:raise ValueError('invalid caps')
    candidates={}
    for c in config['candidates']:
        if c['id'] in candidates:raise ValueError('duplicate candidate')
        candidates[c['id']]=(root/c['engine']).resolve()
    if not candidates:raise ValueError('no candidates')
    contract={'schema':config['schema'],'config':config,'input_sha256':sha(fens_path),
              'weights_sha256':sha(weights),'engines':{k:sha(v) for k,v in candidates.items()},
              'runner_sha256':sha(Path(__file__)),'positions':len(fens)}
    fingerprint=digest(contract)
    if dry:
        print(json.dumps({'contract_sha256':fingerprint,'contract':contract},indent=2));return
    if run_dir.exists() and not resume:raise ValueError('run exists; use --resume')
    run_dir.mkdir(parents=True,exist_ok=True)
    with (run_dir/'run.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('another pilot writer holds the lock')
        manifest=run_dir/'manifest.json'
        if manifest.exists():
            if json.loads(manifest.read_text())['contract_sha256']!=fingerprint:raise ValueError('resume contract mismatch')
        else:
            if (run_dir/'records.jsonl').exists():raise ValueError('journal without manifest')
            atomic(manifest,{'contract_sha256':fingerprint,'contract':contract})
        journal=run_dir/'records.jsonl'
        records=recover(journal)
        tasks=[(d,c,i) for d in depths for c in candidates for i in range(len(fens))]
        if len(records)>len(tasks):raise ValueError('too many records')
        failed=set()
        for r,t in zip(records,tasks):
            if (r['depth'],r['candidate'],r['position'])!=t:raise ValueError('journal task mismatch')
            if r['status']!='complete':failed.add(t[:2])
        with journal.open('ab') as out:
            for index in range(len(records),len(tasks)):
                if STOP_REQUESTED or (run_dir/'STOP').exists():
                    atomic(run_dir/'status.json',{'status':'stopped','next_index':index});return
                d,c,i=tasks[index]
                if (d,c) in failed:
                    result={'status':'skipped_after_cell_failure','elapsed_s':0}
                else:
                    result=search(candidates[c],weights,fens[i],d,config['node_cap'],config['timeout_s'],watch_parent=True)
                    if STOP_REQUESTED and result['status']!='complete':
                        atomic(run_dir/'status.json',{'status':'interrupted','next_index':index});return
                record={'index':index,'depth':d,'candidate':c,'position':i,**result}
                out.write(canonical({'record':record,'sha256':digest(record)})+b'\n');out.flush();os.fsync(out.fileno())
                records.append(record)
                if result['status']!='complete':failed.add((d,c))
                if i%25==0 or i+1==len(fens):
                    print(f'pilot depth={d} candidate={c} position={i+1}/{len(fens)} status={result["status"]}',flush=True)
                atomic(run_dir/'status.json',{'status':'running','next_index':index+1})
                if i+1==len(fens):atomic(run_dir/'results.json',summarize(records,config,len(fens)))
        summary=summarize(records,config,len(fens))
        atomic(run_dir/'results.json',summary)
        atomic(run_dir/'status.json',{'status':'complete','records':len(records),'invalid_cells':len(failed)})
        print('pilot complete',flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',type=Path,required=True)
    p.add_argument('--run-dir',type=Path,required=True)
    p.add_argument('--resume',action='store_true')
    p.add_argument('--dry-run',action='store_true')
    a=p.parse_args()
    def request_stop(signum,frame):
        global STOP_REQUESTED
        STOP_REQUESTED=True
    for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,request_stop)
    try:run(a.config.resolve(),a.run_dir.resolve(),a.resume,a.dry_run)
    except (ValueError,OSError,KeyError) as e:p.exit(1,f'fatal: {e}\n')


if __name__=='__main__':main()
