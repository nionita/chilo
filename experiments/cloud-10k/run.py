"""One sequential worker, atomic checkpoints, explicit pilot and continuation."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def encode(value):
    return json.dumps(value, separators=(',', ':'), sort_keys=True).encode()


def probe(root, lane, depth, cap):
    fp = 2 if lane == 'off' else 3
    cmd = ['./probe', 'weights.bin', '250', '300', str(174 if fp==2 else lane), '501', '752', '0', '5', '3']
    request = '\n'.join([f'{fp} {depth} {cap} 0 0 - 0 0',
                         root['start_fen'], root['fen'], ' '.join(root['history']), ''])
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
        try:
            raw = proc.communicate(request, timeout=60)[0]
        except subprocess.TimeoutExpired:
            while True:
                print('Still searching', root['id'], lane, time.ctime())
                try:
                    raw = proc.communicate(timeout=60)[0]
                    break
                except subprocess.TimeoutExpired:
                    continue
        require(proc.returncode == 0, 'Probe failed on '+root['id'])
    lines = raw.splitlines()
    tag, move, score, h, total, completed, _, _, *cuts = lines.pop().split()
    marker, partial, interrupted, count, discarded = lines.pop().split()
    trace = []
    for line in lines:
        d, n, u, s = line.split()
        require(int(d) == len(trace)+1, 'Iteration gap')
        trace.append([int(n), u, int(s)])
    lower = bool(int(partial))
    limit = len(trace)==depth
    require(tag=='result' and marker=='partial' and trace and len(trace)+lower==int(h)
            and trace[-1][0]==int(completed)<=int(total)<=cap
            and (int(total)==cap or (limit and int(total)==int(completed)))
            and (lower or trace[-1][1:]==[move,int(score)])
            and (not lower or (int(interrupted)==int(h) and int(count)>0))
            and not any(map(int,cuts[fp:])), f"Invalid result {root['id']} {lane} {cap} {raw}")
    return dict(trace=trace, nodes=int(total), cuts=list(map(int,cuts)), depth_limit=limit,
                decision=[int(h),move,int(score)], lower_bound=lower,
                interrupted=[int(interrupted),int(count),discarded])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['check', 'pilot', 'full', 'collect'])
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    require('avx2' in Path('/proc/cpuinfo').read_text().lower().split(), 'Linux AVX2 CPU required')
    config = json.loads(Path('manifest.json').read_text())
    for name, value in config['files'].items():
        require(digest(name)==value, 'Payload mismatch '+name)
    for name,value in config['inputs'].items():
        local=Path(name)
        if not local.exists():
            source=next((p/name for p in map(Path,['../chilo-d3-nodes-20261220','../chilo-d2-depth-20261220'])
                         if (p/name).is_file() and digest(p/name)==value),local)
            require(source.is_file() and digest(source)==value, 'Missing verified prior input '+name)
            local.write_bytes(source.read_bytes())
        require(digest(local)==value, 'Input mismatch '+name)
    roots = json.loads(Path('roots.json').read_text())
    require(len(roots)==len({r['id'] for r in roots})==10000, 'Wrong input')
    for test in config['checks']:
        require(probe(roots[test['index']], test['lane'], 64, 30000)==test['expected'], 'Parity failure')
    print('Checks passed. 10000 roots, 60 in pilot, one worker.')
    if args.mode=='check':
        return
    contract = digest('manifest.json')
    out = Path('run')
    if not args.resume and args.mode!='collect':
        out.mkdir()
        (out/'contract').write_text(contract)
    require((out/'contract').read_text()==contract, 'Run contract mismatch')
    lock = (out/'lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    jobs = roots[:60] if args.mode=='pilot' else roots
    files = []
    pending = []
    for i,r in enumerate(jobs):
        path = out/f'{i:04d}.json'
        files.append(path)
        if path.exists():
            record = json.loads(path.read_text())
            checksum = record.pop('checksum')
            require(hashlib.sha256(encode(record)).hexdigest()==checksum and
                    (record['contract'],record['id'])==(contract,r['id']) and
                    len(record['results'])==12, 'Bad record '+str(path))
        else:
            pending.append((r,path))
    print(len(jobs)-len(pending),'of',len(jobs),'roots saved')
    if args.mode=='collect':
        require(not pending, 'Full run incomplete')
        target = Path('/tmp')/(config['name']+'-results.tgz')
        with tarfile.open(target,'x:gz') as archive:
            for path in [Path('manifest.json'), out/'contract', *files]:
                archive.add(path)
        print(digest(target), target)
        return
    (out/'pid').write_text(str(os.getpid())+'\n')
    start = last = time.monotonic()
    for count,(r,path) in enumerate(pending,1):
        if (out/'STOP').exists():
            print('Paused at',path)
            return
        before = time.monotonic()
        results = []
        for lane in config['lanes']:
            for b in config['budgets']:
                result = probe(r,lane,64,b)
                results.append(dict(result,lane=lane,budget=b))
                if result['depth_limit']:
                    print('Depth limit',r['id'],lane,b,result['nodes'])
            for short in results[-3:-1]:
                require(short['trace']==result['trace'][:len(short['trace'])],
                        f"Nonrepeatable prefix {r['id']} {lane}")
        record = dict(results=results, contract=contract, id=r['id'], seconds=time.monotonic()-before)
        record['checksum'] = hashlib.sha256(encode(record)).hexdigest()
        tmp = path.with_suffix('.tmp')
        with tmp.open('wb') as f:
            f.write(encode(record))
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
        now = time.monotonic()
        if now-last>=30 or count in (1,len(pending)):
            print(time.ctime(),len(jobs)-len(pending)+count,'/',len(jobs),r['id'],'ETA minutes',round((now-start)*(len(pending)-count)/count/60,1))
            last = now
    print(args.mode,'complete, elapsed seconds',round(time.monotonic()-start,1))


if __name__=='__main__':
    main()
