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
    cmd = ['./probe', 'weights.bin', '250', str(lane or 51), '174', '501', '752', '0', '5', '3']
    request = '\n'.join([f'{2 if lane else 1} {depth} {cap} 0 0 - 0 0',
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
    trace = []
    for line in lines:
        d, n, u, s = line.split()
        require(int(d) == len(trace)+1, 'Iteration gap')
        trace.append([int(n), u, int(s)])
    require(tag == 'result' and len(trace) == int(h) and trace[-1] == [int(completed), move, int(score)]
            and int(completed) <= int(total) <= cap and (len(trace) == depth or int(total) == cap)
            and not any(map(int, cuts[2 if lane else 1:])), 'Invalid search result')
    return dict(trace=trace, nodes=int(total), capped=len(trace)<depth)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['check', 'pilot', 'full', 'collect'])
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    require('avx2' in Path('/proc/cpuinfo').read_text().lower().split(), 'Linux AVX2 CPU required')
    config = json.loads(Path('manifest.json').read_text())
    for name, value in config['files'].items():
        require(digest(name)==value, 'Payload mismatch '+name)
    roots = json.loads(Path('roots.json').read_text())
    require(len(roots)==len({r['id'] for r in roots})==3200, 'Wrong input')
    for test in config['checks']:
        require(probe(roots[test['index']], test['lane'], 6, 100000000)==test['expected'], 'Parity failure')
    print('Checks passed. 3200 roots, 60 in pilot, one worker.')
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
    jobs = [(i,r,lane) for i,r in enumerate(roots) for lane in r['lanes']]
    if args.mode=='pilot':
        jobs = [job for job in jobs if job[0]<60]
    files = []
    pending = []
    for i,r,lane in jobs:
        path = out/f'{i:04d}-{lane}.json'
        files.append(path)
        if path.exists():
            record = json.loads(path.read_text())
            checksum = record.pop('checksum')
            require(hashlib.sha256(encode(record)).hexdigest()==checksum and
                    (record['contract'],record['id'],record['lane'])==(contract,r['id'],lane),
                    'Bad record '+str(path))
        else:
            pending.append((r,lane,path))
    print(len(jobs)-len(pending),'of',len(jobs),'searches saved')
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
    for count,(r,lane,path) in enumerate(pending,1):
        if (out/'STOP').exists():
            print('Paused at',path)
            return
        before = time.monotonic()
        result = probe(r,lane,10,100000000)
        record = dict(result, contract=contract, id=r['id'], lane=lane, seconds=time.monotonic()-before)
        record['checksum'] = hashlib.sha256(encode(record)).hexdigest()
        tmp = path.with_suffix('.tmp')
        with tmp.open('wb') as f:
            f.write(encode(record))
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
        now = time.monotonic()
        if now-last>=30 or count in (1,len(pending)) or result['capped']:
            print(time.ctime(),len(jobs)-len(pending)+count,'/',len(jobs),r['id'],lane,
                  'depth',len(result['trace']),'ETA minutes',round((now-start)*(len(pending)-count)/count/60,1))
            last = now
    print(args.mode,'complete, elapsed seconds',round(time.monotonic()-start,1))


if __name__=='__main__':
    main()
