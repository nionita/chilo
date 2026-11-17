#!/usr/bin/env python3
"""Single-worker NMP BO over complete fixed-depth node sums; Linux only."""
import argparse
import contextlib
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import random
import shutil
import signal
import subprocess
import sys
import time

import numpy as np
from tinibo import BayesianOptimizer
import tinibo
import run_nmp_depth_pilot as pilot

SCHEMA='chilo.nmp_bo.v1'
SOURCES=['attack.cpp','movegen.cpp','make_unmake.cpp','perft_lib.cpp','eval.cpp','search.cpp','syzygy.cpp','fathom.cpp','chilo.cpp']
HEADERS=['engine.h','chess_position.h','chess_tables.h','search_pruning.h','search_nmp.h',
         'generated/generated_nnue_weights.h','search_lmr.h','third_party/picosha2.h',
         'third_party/fathom/tbprobe.h','third_party/fathom/tbprobe.c',
         'third_party/fathom/tbconfig.h','third_party/fathom/tbchess.c','third_party/fathom/stdendian.h']
FIXED=['-DCHILO_FUTILITY_MAX_DEPTH=5','-DCHILO_FUTILITY_MARGINS=0,19,68,134,204,249,0,0',
       '-DCHILO_RFP_ENABLED=1','-DCHILO_RFP_TT_NONLINEAR=0','-DCHILO_RFP_MAX_DEPTH=6',
       '-DCHILO_RFP_MARGIN_PER_DEPTH=100','-DCHILO_NMP_GATED_DYNAMIC=1',
       '-DCHILO_NMP_MIN_BETA=-2000','-DCHILO_NMP_REDUCTION_DEPTH_DIVISOR=4',
       '-DCHILO_NMP_REDUCTION_EVAL_DIVISOR=512']
MODEL=dict(kernel='matern52',acquisition='ucb',kappa=.5,gp_ard=True,gp_fit_mode='scaled',
           noise_mode='learned',gp_length_scale_bounds=[.05,10],gp_n_restarts=8,
           gp_max_iter=100,gp_restart_strategy='coverage',n_restarts=0,
           duplicate_policy='ignore',pool_observed_policy='exclude')
STOP=False


def atomic(path,value):
    temp=path.with_suffix(path.suffix+'.tmp')
    with temp.open('w') as f:
        json.dump(value,f,indent=2,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
    temp.replace(path)
    fd=os.open(path.parent,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def design(seed,bounds):
    """Eight 2D points per base: corners plus a four-stratum Latin interior."""
    rng=random.Random(seed);points=[]
    (lo,hi),(ml,mh),(bl,bh)=bounds
    for b in range(bl,bh+1):
        plane=[[lo,ml,b],[lo,mh,b],[hi,ml,b],[hi,mh,b]]
        order=list(range(4));rng.shuffle(order)
        for i,j in enumerate(order):
            plane.append([round(lo+(i+.5)*(hi-lo)/4),round(ml+(j+.5)*(mh-ml)/4),b])
        rng.shuffle(plane);points.extend(plane)
    rng.shuffle(points)
    return points


def pool(bounds,excluded):
    return np.asarray([[o,m,b] for b in range(bounds[2][0],bounds[2][1]+1)
                       for o in range(bounds[0][0],bounds[0][1]+1)
                       for m in range(bounds[1][0],bounds[1][1]+1)
                       if (o,m,b) not in excluded],dtype=float)


def read_config(path):
    c=json.loads(path.read_text())
    allowed={'schema','source_dir','weights','input','positions','depth','node_cap','timeout_s',
             'bounds','bootstrap','bo_points','seed','compiler','model'}
    if c.get('schema')!=SCHEMA or set(c)-allowed:raise ValueError('invalid NMP BO config')
    if c['bounds']!=[[-400,400],[5,30],[2,4]]:raise ValueError('this experiment requires agreed integer bounds')
    if type(c['positions'])!=int or c['positions']<1 or type(c['depth'])!=int or not 1<=c['depth']<64:
        raise ValueError('invalid positions/depth')
    for k in ('bo_points','seed','node_cap'):
        if type(c[k])!=int or c[k]<(1 if k=='node_cap' else 0):raise ValueError(f'invalid {k}')
    if not math.isfinite(c['timeout_s']) or c['timeout_s']<=0:raise ValueError('invalid watchdog')
    points=c['bootstrap']
    if points!=design(c['seed'],c['bounds']):raise ValueError('bootstrap must match the frozen 24-point design')
    if c.get('model',MODEL)!=MODEL:raise ValueError('model differs from the qualified experiment preset')
    env={k:(path.parent/c[k]).resolve() for k in ('source_dir','weights','input')}
    fens=[s.strip() for s in env['input'].read_text().splitlines() if s.strip()]
    if len(fens)!=c['positions'] or any(len(f.split())!=6 for f in fens):raise ValueError('corpus count/FEN mismatch')
    compiler=shutil.which(c.get('compiler','g++'))
    if not compiler:raise ValueError('C++ compiler not found; setup never installs it implicitly')
    capture=io.StringIO()
    with contextlib.redirect_stdout(capture):np.show_config()
    threads={k:os.environ.get(k) for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')}
    if any(v!='1' for v in threads.values()):raise ValueError('set all BLAS/OpenMP thread limits to 1')
    identity={'config':c,'inputs':{k:pilot.sha(env[k]) for k in ('input','weights')},
        'source':{k:pilot.sha(env['source_dir']/k) for k in SOURCES+HEADERS},
        'compiler':{'path':compiler,'version':subprocess.check_output([compiler,'--version'],text=True),
                    'machine':subprocess.check_output([compiler,'-dumpmachine'],text=True).strip()},
        'runtime':{'python':sys.version,'numpy':np.__version__,'machine':platform.machine(),
                   'libc':platform.libc_ver(),'numpy_config':capture.getvalue(),'threads':threads},
        'scripts':{p.name:pilot.sha(p) for p in (Path(__file__),Path(pilot.__file__))},
        'tinibo':{p.name:pilot.sha(p) for p in Path(tinibo.__file__).parent.glob('*.py')}}
    return c,env,fens,compiler,identity


def optimizer(c):
    return BayesianOptimizer(None,c['bounds'],seed=c['seed'],n_init=24,**MODEL)


def build_engine(root,source,compiler,params,source_id):
    key=pilot.digest({'source':source_id,'params':params,'fixed':FIXED})
    directory=root/'builds'/key;directory.mkdir(parents=True,exist_ok=True)
    exe=directory/'chilo';receipt=directory/'build.json'
    if receipt.exists():
        r=json.loads(receipt.read_text())
        if r['sha256']!=pilot.sha(exe):raise ValueError('cached executable changed')
        return exe,r['sha256']
    offset,mult,base=params
    output=directory/'chilo.tmp'
    command=[compiler,'-Ithird_party/fathom','-std=c++17','-Wall','-Wextra','-pedantic','-O3','-DNDEBUG','-DCHILO_AVX2','-mavx2',
             *FIXED,f'-DCHILO_NMP_EVAL_OFFSET={offset}',f'-DCHILO_NMP_EVAL_DEPTH_MULTIPLIER={mult}',
             f'-DCHILO_NMP_REDUCTION_BASE={base}',f'-DCHILO_VERSION_OVERRIDE=0.7.6-nmpbo-{offset}_{mult}_{base}',
             '-o',str(output),*SOURCES]
    with (directory/'compile.log').open('wb') as log:
        subprocess.run(command,cwd=source,stdout=log,stderr=subprocess.STDOUT,check=True,
                       preexec_fn=pilot.parent_death_signal)
    output.replace(exe)
    r={'key':key,'params':params,'command':command,'sha256':pilot.sha(exe)}
    atomic(receipt,r)
    return exe,r['sha256']


def stopped(root):return STOP or (root/'STOP').exists()


def evaluate(root,pending,c,env,fens,compiler,identity):
    point=root/'measurements'/f'{pending["index"]:04d}';point.mkdir(parents=True,exist_ok=True)
    exe,exe_hash=build_engine(root,env['source_dir'],compiler,pending['params'],
                             pilot.digest({'source':identity['source'],'compiler':identity['compiler']}))
    expected={'index':pending['index'],'params':pending['params'],'engine_sha256':exe_hash,
              'measurement':pilot.digest({k:identity[k] for k in ('inputs','source','compiler') }),
              'depth':c['depth'],'node_cap':c['node_cap'],'timeout_s':c['timeout_s']}
    meta=point/'manifest.json'
    if meta.exists():
        if json.loads(meta.read_text())!=expected:raise ValueError('measurement identity mismatch')
    else:
        if (point/'records.jsonl').exists():raise ValueError('unidentified measurement journal')
        atomic(meta,expected)
    records=pilot.recover(point/'records.jsonl')
    if len(records)>len(fens):raise ValueError('measurement journal too long')
    for r in records:
        if r['depth']!=c['depth'] or r['status'] not in ('complete','timeout','engine_error','incomplete_depth'):
            raise ValueError('invalid measurement journal')
    failed=any(r['status']!='complete' for r in records)
    total=sum(r['last_iteration']['nodes'] for r in records if r['status']=='complete')
    with (point/'records.jsonl').open('ab') as journal:
        while len(records)<len(fens) and not failed:
            if stopped(root):return None
            i=len(records)
            r=pilot.search(exe,env['weights'],fens[i],c['depth'],c['node_cap'],c['timeout_s'],watch_parent=True)
            # Shutdown may kill the child first; never commit that as a bad parameter point.
            if stopped(root) and r['status']!='complete':return None
            if r['status']=='complete':
                if r['last_iteration']['depth']!=c['depth']:raise ValueError('wrong completed depth')
                total+=r['last_iteration']['nodes'];r['stderr']=''
            r.update(index=i,depth=c['depth'])
            journal.write(pilot.canonical({'record':r,'sha256':pilot.digest(r)})+b'\n')
            journal.flush();os.fsync(journal.fileno());records.append(r)
            failed=r['status']!='complete'
            if (i+1)%100==0 or failed or i+1==len(fens):
                status={'status':'running','point':pending['index'],'phase':pending['phase'],
                        'params':pending['params'],'positions_done':i+1,'positions':len(fens),'partial_nodes':total}
                atomic(root/'status.json',status)
                print(f'NMP BO {pending["phase"]} point={pending["index"]+1} params={pending["params"]} positions={i+1}/{len(fens)} nodes={total} status={r["status"]}',flush=True)
    valid=not failed and len(records)==len(fens)
    result={'index':pending['index'],'params':pending['params'],'phase':pending['phase'],
            'positions_done':len(records),'valid':valid,'nodes':total if valid else None,
            'y':math.log(total) if valid else None,'elapsed_s':sum(r['elapsed_s'] for r in records),
            'journal_sha256':pilot.sha(point/'records.jsonl'),'engine_sha256':exe_hash,
            'proposal':pending['proposal']}
    atomic(point/'result.json',result)
    return result


def validate_state(state,c):
    if state.get('schema')!=SCHEMA:raise ValueError('invalid BO state schema')
    completed=state['completed']
    if [r['index'] for r in completed]!=list(range(len(completed))):raise ValueError('invalid completed sequence')
    seen=set()
    for r in completed:
        key=tuple(r['params'])
        if len(key)!=3 or any(type(v)!=int or not lo<=v<=hi for v,(lo,hi) in zip(key,c['bounds'])):
            raise ValueError('invalid completed tuple')
        if key in seen:raise ValueError('duplicate measurement tuple')
        seen.add(key)
        if r['index']<24 and r['params']!=c['bootstrap'][r['index']]:raise ValueError('bootstrap sequence changed')
        if r['valid'] and (r['positions_done']!=c['positions'] or r['nodes']<=0 or r['y']!=math.log(r['nodes'])):
            raise ValueError('invalid complete measurement target')
    opt=BayesianOptimizer.from_state(state['optimizer'])
    if opt.get_state()['settings']!=optimizer(c).get_state()['settings']:raise ValueError('checkpoint model settings changed')
    expected_x=[[float(v) for v in r['params']] for r in completed if r['valid']]
    expected_y=[r['y'] for r in completed if r['valid']]
    observed=opt.get_state()['observations']
    if observed['x']!=expected_x or observed['y']!=expected_y or observed['noise_variance']!=[0.0]*len(expected_y):
        raise ValueError('optimizer/results mismatch')
    pending=state['pending']
    if pending and (pending['index']!=len(completed) or tuple(pending['params']) in seen):
        raise ValueError('invalid reserved proposal')
    if pending:
        key=pending['params']
        if len(key)!=3 or any(type(v)!=int or not lo<=v<=hi for v,(lo,hi) in zip(key,c['bounds'])):
            raise ValueError('invalid pending tuple')
        if pending['index']<24 and key!=c['bootstrap'][pending['index']]:raise ValueError('reserved bootstrap point changed')
    return opt


def run(path,root,resume=False,dry=False,extend=None):
    c,env,fens,compiler,identity=read_config(path)
    fingerprint=pilot.digest(identity)
    if dry:
        print(json.dumps({'schema':SCHEMA,'contract_sha256':fingerprint,'positions':len(fens),
                          'bootstrap':24,'bo_points':c['bo_points'],'identity':identity},indent=2));return
    if root.exists() and not resume:raise ValueError('run exists; use --resume')
    root.mkdir(parents=True,exist_ok=True)
    with (root/'run.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('another BO writer is active')
        manifest=root/'manifest.json'
        state_path=root/'state.json'
        if manifest.exists():
            if json.loads(manifest.read_text())['contract_sha256']!=fingerprint:raise ValueError('resume contract/runtime mismatch')
        else:
            if extend is not None:raise ValueError('cannot extend an uninitialized run')
            if state_path.exists():raise ValueError('state without manifest')
            atomic(manifest,{'schema':SCHEMA,'contract_sha256':fingerprint,'identity':identity})
        if state_path.exists():state=json.loads(state_path.read_text())
        else:
            state={'schema':SCHEMA,'completed':[],'pending':None,'optimizer':optimizer(c).get_state()}
            atomic(state_path,state)
        opt=validate_state(state,c)
        limits=root/'limits.json'
        if not limits.exists():atomic(limits,{'bo_points':c['bo_points'],'history':[]})
        limit=json.loads(limits.read_text())
        if type(limit.get('bo_points'))!=int or limit['bo_points']<c['bo_points']:
            raise ValueError('invalid BO budget control')
        if len(state['completed'])>24+limit['bo_points']:raise ValueError('budget below completed history')
        if extend is not None:
            if extend<=limit['bo_points']:raise ValueError('new BO point budget must increase')
            limit['history'].append({'previous':limit['bo_points'],'new':extend,'completed':len(state['completed'])})
            limit['bo_points']=extend;atomic(limits,limit);print('BO budget extended; no search started');return
        # Revalidate completed durable evidence once, not game-by-game or at every ask.
        for r in state['completed']:
            point=root/'measurements'/f'{r["index"]:04d}'
            if json.loads((point/'result.json').read_text())!=r or pilot.sha(point/'records.jsonl')!=r['journal_sha256']:
                raise ValueError('completed measurement changed')
        while len(state['completed'])<24+limit['bo_points']:
            if stopped(root):
                atomic(root/'status.json',{'status':'stopped','completed':len(state['completed']),'pending':state['pending']});return
            if state['pending'] is None:
                index=len(state['completed'])
                if index<24:params=c['bootstrap'][index];proposal=None;phase='bootstrap'
                else:
                    if not all(r['valid'] for r in state['completed'][:24]):
                        raise ValueError('bootstrap coverage incomplete: inspect invalid roots/budgets before BO')
                    s=opt.ask(candidates=pool(c['bounds'],{tuple(r['params']) for r in state['completed']}),return_info=True)
                    params=[int(x) for x in s.x];phase='bo'
                    proposal={'mean':s.mean,'std':s.std,'acquisition':s.acquisition_value,'diagnostics':s.diagnostics}
                state['pending']={'index':index,'params':params,'phase':phase,'proposal':proposal}
                state['optimizer']=opt.get_state();atomic(state_path,state)
            result=evaluate(root,state['pending'],c,env,fens,compiler,identity)
            if result is None:
                atomic(root/'status.json',{'status':'stopped','completed':len(state['completed']),'pending':state['pending']});return
            if result['valid']:opt.tell(result['params'],result['y'],noise_variance=0.0)
            state['completed'].append(result);state['pending']=None;state['optimizer']=opt.get_state()
            atomic(state_path,state)
            valid=[r for r in state['completed'] if r['valid']]
            best=min(valid,key=lambda r:r['nodes']) if valid else None
            atomic(root/'results.json',{'schema':SCHEMA,'completed':len(state['completed']),
                                       'best':best,'measurements':state['completed']})
            print(f'NMP BO measured point={result["index"]+1} params={result["params"]} nodes={result["nodes"]} valid={result["valid"]}',flush=True)
        atomic(root/'status.json',{'status':'complete','measurements':len(state['completed'])})


def main():
    global STOP
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',type=Path,required=True);p.add_argument('--run-dir',type=Path,required=True)
    p.add_argument('--resume',action='store_true');p.add_argument('--dry-run',action='store_true')
    p.add_argument('--extend-bo-points',type=int,help='increase total BO-guided budget while stopped; no search')
    a=p.parse_args()
    def request_stop(signum,frame):
        global STOP
        STOP=True
    for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,request_stop)
    try:run(a.config.resolve(),a.run_dir.resolve(),a.resume,a.dry_run,a.extend_bo_points)
    except (ValueError,OSError,KeyError,subprocess.CalledProcessError) as e:p.exit(1,f'fatal: {e}\n')


if __name__=='__main__':main()
