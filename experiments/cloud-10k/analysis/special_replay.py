"""One-worker, bounded follow-up of four influential D3 disagreements."""
from pathlib import Path
import json
import os
import sys
import chess.engine
from pipeline import package, verified, require, encode, sha, SF, ENGINE
from component_special import value, pilot_cases

PAIRS = '0f42f40b2202f403dbd79f16d5aeb5a484a9673404e5ee76fa199b6a9b8cba47'


def replay(folder):
    pkg = folder.parent/'cloud-packages/chilo-fp-10k-20261221'
    helper = folder.parent/'futility-results-20261221'
    cfg,roots = package(pkg)
    for name in ('probe','run.py'):
        verified(pkg/name,cfg['files'][name])
    verified(pkg/'weights.bin',cfg['inputs']['weights.bin'])
    verified(helper/'engine.py',ENGINE)
    verified(helper/'stockfish-16',SF)
    sys.path[:0] = [str(pkg),str(helper)]
    import run
    import engine
    os.chdir(pkg)
    pairs = json.loads(verified(folder/'special.json',PAIRS))
    for q in pilot_cases(pairs):
        root = roots[q['i']]
        board = chess.Board(root['start_fen'])
        for u in root['history']:
            board.push_uci(u)
        require(board.fen(en_passant='fen')==root['fen'],q['id'])
        def saved(label,fn):
            path = folder/f"pilot-{q['i']}-{label}.json"
            key = sha(encode([PAIRS,q,16,24000000,12000000,label,SF,ENGINE]))
            if not path.exists():
                row = dict(key=key,data=fn())
                row['checksum'] = sha(encode(row))
                tmp = path.with_suffix('.tmp')
                tmp.write_bytes(encode(row))
                tmp.replace(path)
            row = json.loads(path.read_bytes())
            check = row.pop('checksum')
            require(row['key']==key and sha(encode(row))==check,label)
            return row['data']
        print(q['id'],q['margin'],q['h'],q['a'],q['b'],q['d'],q['later'])
        final = []
        for m,name in [('off','off'),(q['margin'],'trace')]:
            t = saved(name,lambda:run.probe(root,m,16,24000000))['trace']
            final.append(t[-1][1])
            n = min(len(t),len(q[name]))
            require(t[:n]==q[name][:n],q['id'])
            print(m,len(t),t[-1][0],[r[1] for r in t[q['h']-1:]])
        def judge():
            with engine.UciEngine(helper/'stockfish-16',{'Threads':1,'Hash':64}) as e:
                return engine.reference_search(e,board,board.turn,chess.engine.Limit(nodes=12000000),board.parse_uci(u))
        scores = []
        for u in dict.fromkeys([q['a'],q['b'],*final]):
            r = saved(u,judge)
            require(r['pv'][0]==u and r['nodes']>0,u)
            scores.append(value(r,board))
            print(u,r['cp'],r['mate'],r['depth'],r['nodes'],r['pv'][:8])
        print('D12M',scores[0]-scores[1])


if __name__=='__main__':
    replay(Path(sys.argv[1]).resolve())
