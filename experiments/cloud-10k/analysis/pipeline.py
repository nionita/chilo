"""Offline verified import. Only the explicit judge command starts engines."""
import argparse
from collections import Counter
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

import chess
import chess.engine

CONTRACT = 'c476565453645d126b847285a73ad3b857006f8361a7834c63da312ca3d7171d'
ENGINE = '8e6d4ee091c1d7ebd6bb0e63cb48a31a0fd7c90eb2a19e02f8f3a632cfe75ff4'
SF = '00628bd9c9855c1b7ff93d7f8d51b413586cdc6336fe637f9a14a61531a05aca'
CAPS = (125000, 200000, 320000)
GRID = (100000, 125000, 160000, 200000, 250000, 320000)
LANES = ('off', 0, 174, 750)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()


def verified(path, digest):
    data = path.read_bytes()
    require(sha(data) == digest, str(path))
    return data


def package(path):
    cfg = json.loads(verified(path/'manifest.json', CONTRACT))
    roots = json.loads(verified(path/'roots.json', cfg['files']['roots.json']))
    require(len(roots) == len({r['id'] for r in roots}) == 10000, 'root count')
    return cfg, roots


def completed(trace, cap):
    # The root loop discards the current move at nodes >= nodeLimit.
    return [t for t in trace if t[0] < cap]


def build(root, raw):
    r = json.loads(raw)
    rid = root['id']
    checksum = r.pop('checksum')
    require(sha(encode(r)) == checksum and r['id'] == rid and r['contract'] == CONTRACT, rid)
    lookup = {(q['lane'], q['budget']): q for q in r['results']}
    require(len(r['results']) == 12 and set(lookup) == {(m,b) for m in LANES for b in CAPS}, rid)
    board = chess.Board(root['fen'])
    legal = {m.uci() for m in board.legal_moves}
    points = {}
    ties = []
    for m in LANES:
        full = lookup[m,320000]['trace']
        for b in CAPS:
            q = lookup[m,b]
            t = q['trace']
            d = len(t)
            p = q['lower_bound']
            h, u, s = q['decision']
            stop, count, _ = q['interrupted']
            require(0 < d <= 64 and q['depth_limit'] == (d == 64)
                    and t == full[:d] and t[-1][0] <= q['nodes'] <= b
                    and (q['nodes'] == b or (d == 64 and q['nodes'] == t[-1][0]))
                    and all(v in legal and n > 0 for n,v,_ in t)
                    and all(x[0] < y[0] for x,y in zip(t,t[1:]))
                    and len(q['cuts']) == 5 and not any(q['cuts'][2 if m == 'off' else 3:])
                    and u in legal and h == d + p
                    and ((stop == h and count > 0) if p else [u,s] == t[-1][1:]),
                    (rid, m, b))
            if b != 320000:
                require(t == completed(full,b) or (t[-1][0] == b and t[:-1] == completed(full,b)),
                        (rid, m, b, 'prefix boundary'))
        for b in GRID:
            if any(n == b for n,_,_ in full):
                ties.append([m,b])
            q = lookup.get((m,b))
            t = q['trace'] if q else completed(full,b)
            require(t, (rid, m, b))
            points[m,b] = [len(t), t[-1][1], q['decision'][1] if q else None]
    ref = lookup['off',320000]['trace']
    pairs = []
    for b in GRID:
        for m in LANES[1:]:
            pairs.append([b,m,*points['off',b],*points[m,b]])
    return dict(id=rid, split=root['split'], phase=root['phase'], ply=board.ply(),
                pairs=pairs, ties=ties, ref=ref, target=max(x[5] for x in pairs),
                limits=[[m,b] for (m,b),q in lookup.items() if q['depth_limit']],
                source=checksum)


def needed(job, ref):
    moves = set()
    for _,_,_,a,pa,h,z,pz in job['pairs']:
        choices = {a,z,pa,pz}
        if h <= len(ref):
            choices.add(ref[h-1][1])
        choices.discard(None)
        if len(choices)>1:
            moves.update(choices)
    return sorted(moves)


def ingest(pkg, archive, digest, out):
    cfg, roots = package(pkg)
    require(sha(archive.read_bytes()) == digest, 'return archive SHA256')
    out.mkdir()
    counts = Counter()
    with tarfile.open(archive, 'r|gz') as tar, (out/'queue.tmp').open('wb') as stream:
        def read(name):
            item = tar.next()
            require(item and item.isfile() and item.name == name and item.size < 1000000, name)
            return tar.extractfile(item).read()
        require(sha(read('manifest.json')) == CONTRACT and read('run/contract') == CONTRACT.encode(),
                'wrong return contract')
        for i, root in enumerate(roots):
            job = build(root, read(f'run/{i:04d}.json'))
            job['moves'] = needed(job, job['ref'])
            counts.update({root['split']:1, 'moves':len(job['moves']),
                           'extension':int(job['target']>len(job['ref'])),
                           'limit_roots':int(bool(job['limits'])), 'ties':len(job['ties'])})
            stream.write(encode(job)+b'\n')
        require(tar.next() is None, 'unexpected extra records')
    (out/'queue.tmp').rename(out/'queue')
    receipt = dict(archive=digest, queue=sha((out/'queue').read_bytes()), counts=counts,
                   contract=CONTRACT, code=sha(Path(__file__).read_bytes()), judge=SF, helper=ENGINE)
    (out/'receipt').write_bytes(encode(receipt))
    print(receipt)


def jobs(out):
    receipt = json.loads((out/'receipt').read_bytes())
    require(receipt['contract']==CONTRACT and receipt['code']==sha(Path(__file__).read_bytes())
            and receipt['judge']==SF and receipt['helper']==ENGINE, 'analysis contract changed')
    return map(json.loads, verified(out/'queue',receipt['queue']).splitlines())


def extend(pkg, root, job):
    ref = job['ref']
    h = job['target']
    if h <= len(ref):
        return ref
    req = '\n'.join([f'2 {h} 100000000 0 0 - 0 0',root['start_fen'],root['fen'],
                     ' '.join(root['history']),''])
    cmd = ['./probe','weights.bin','250','300','174','501','752','0','5','3']
    lines = subprocess.check_output(cmd,cwd=pkg,input=req,text=True,timeout=1800).splitlines()
    result = lines.pop().split()
    partial = lines.pop().split()
    trace = []
    for line in lines:
        d,n,u,s = line.split()
        require(int(d)==len(trace)+1,job['id'])
        trace.append([int(n),u,int(s)])
    require(trace[:len(ref)] == ref and result[0]=='result' and partial[0]=='partial'
            and int(result[5])==trace[-1][0] and (len(trace)==h or int(result[4])==100000000),
            job['id'])
    return trace


def key(job):
    return sha(encode([CONTRACT,SF,ENGINE,job]))


def load(path, job):
    data = json.loads(path.read_bytes())
    check = data.pop('checksum')
    require(sha(encode(data)) == check and data['key']==key(job)
            and data['ref'][:len(job['ref'])]==job['ref']
            and sorted(data['scores'])==needed(job,data['ref']), str(path))
    return data


def judge(pkg, helper, out):
    cfg, roots = package(pkg)
    for name in ('probe','weights.bin'):
        verified(pkg/name,(cfg['files']|cfg['inputs'])[name])
    verified(helper/'stockfish-16',SF)
    verified(helper/'engine.py',ENGINE)
    sys.path.insert(0,str(helper.resolve()))
    import engine
    lock = (out/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    for i,(job,root) in enumerate(zip(jobs(out),roots,strict=True)):
        require(job['id']==root['id'],i)
        path = out/f'{i:04d}.json'
        if path.exists():
            load(path,job)
            continue
        if (out/'STOP').exists():
            print('paused before',i)
            return
        print(i+1,'/',len(roots),job['id'],flush=True)
        board = chess.Board(root['start_fen'])
        for u in root['history']:
            board.push_uci(u)
        require(board.fen(en_passant='fen')==root['fen'],i)
        ref = extend(pkg,root,job)
        moves = needed(job,ref)
        scores = {}
        if moves:
            with engine.UciEngine((helper/'stockfish-16').resolve(),{'Threads':1,'Hash':64}) as e:
                for u in moves:
                    scores[u] = [engine.reference_search(e,board,board.turn,chess.engine.Limit(nodes=b),
                                                        board.parse_uci(u)) for b in (200000,1000000)]
        data = dict(key=key(job),ref=ref,scores=scores)
        data['checksum'] = sha(encode(data))
        tmp = path.with_suffix('.tmp')
        with tmp.open('wb') as f:
            f.write(encode(data))
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    print('complete')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    sub = cli.add_subparsers(dest='mode', required=True)
    for mode, names in [('ingest','pkg archive digest out'),('judge','pkg helper out')]:
        parser = sub.add_parser(mode)
        for name in names.split():
            parser.add_argument(name, type=str if name=='digest' else Path)
    args = vars(cli.parse_args())
    {'ingest':ingest,'judge':judge}[args.pop('mode')](**args)
