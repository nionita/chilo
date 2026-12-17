"""Measure paired fixed-depth Chilo margins in an isolated run directory."""
import csv
import fcntl
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import subprocess
import os
import re
from select import select
from time import monotonic
import sys
import time

import chess
import chess.engine
import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2) + '\n')
    tmp.replace(path)


def search(config, root, margins):
    cmd = [config['probe'], config['weights'], *map(str, margins), '0', '5', '3']
    request = '\n'.join([f"5 {config['depth']} {config['cap']} 0 0 - 0 0",
                         root['start_fen'], root['fen'], ' '.join(root['history']), ''])
    line = subprocess.check_output(cmd, input=request, text=True).splitlines()[0]
    tag, move, score, depth, nodes, completed, _, _, *cuts = line.split()
    if tag != 'result' or len(cuts) < 5 or int(depth) > config['depth']:
        raise ValueError(line)
    return dict(move=move, score=int(score), depth=int(depth), nodes=int(nodes),
                completed_nodes=int(completed), cuts=list(map(int, cuts[:5])))


class UciEngine:
    def __init__(self, path, options):
        self.path = path
        self.options = options

    def __enter__(self):
        self.process = subprocess.Popen([self.path], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.buffer = b""
        try:
            self.send("uci")
            for _ in self.until("uciok"):
                pass
            for name, value in self.options.items():
                self.send(f"setoption name {name} value {value}")
        except BaseException:
            self.process.kill()
            self.process.communicate()
            raise
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if self.process.poll() is None:
            try:
                self.send("quit")
                self.process.wait(timeout=3)
            except (BrokenPipeError, subprocess.TimeoutExpired):
                self.process.kill()
                self.process.wait()
        self.process.stdin.close()
        self.process.stdout.close()

    def send(self, command):
        self.process.stdin.write((command + "\n").encode("ascii"))
        self.process.stdin.flush()

    def until(self, token):
        deadline = monotonic() + 90
        fd = self.process.stdout.fileno()
        while True:
            line, separator, remaining = self.buffer.partition(b"\n")
            if separator:
                self.buffer = remaining
                message = line.decode(errors="replace").strip()
                yield message
                if message.split()[:1] == [token]:
                    return
                continue
            timeout = max(0, deadline - monotonic())
            if not select([fd], [], [], timeout)[0]:
                raise TimeoutError(f"{self.path.name} did not return {token}")
            chunk = os.read(fd, 65536)
            if not chunk:
                raise EOFError(f"{self.path.name} exited before {token}")
            self.buffer += chunk


def reference_search(engine, board, color, limit, move=None):
    start = monotonic()
    terminal = board.outcome()
    if terminal is not None:
        assert move is None
        return {"cp": 0 if terminal.winner is None else None, "mate": None if terminal.winner is None else 0,
                "pv": [], "depth": 0, "nodes": 0, "seconds": 0.0, "terminal": terminal.termination.name}
    engine.send("ucinewgame")
    engine.send("isready")
    for _ in engine.until("readyok"):
        pass
    history = " ".join(ply.uci() for ply in board.move_stack)
    position = "position fen " + board.root().fen(en_passant="fen")
    engine.send(position + (f" moves {history}" if history else ""))
    command = f"go nodes {limit.nodes}" if limit.nodes else f"go depth {limit.depth}"
    engine.send(command + (f" searchmoves {move.uci()}" if move else ""))
    info = None
    for line in engine.until("bestmove"):
        match = re.search(r"\bscore (cp|mate) (-?\d+)\b", line)
        depth = re.search(r"\bdepth (\d+)\b", line)
        before, separator, pv = line.partition(" pv ")
        if line.startswith("info ") and match and depth and separator and not {"upperbound", "lowerbound"}.intersection(before.split()):
            nodes = re.search(r"\bnodes (\d+)\b", before)
            value = int(match[2]) if board.turn == color else -int(match[2])
            info = {"cp": value if match[1] == "cp" else None, "mate": value if match[1] == "mate" else None,
                    "pv": pv.split(), "depth": int(depth[1]), "nodes": int(nodes[1]) if nodes else None}
    if info is None:
        raise RuntimeError(f"reference returned no exact scored PV on {board.fen()} {move}")
    pv = info["pv"]
    if not pv or (move is not None and pv[0] != move.uci()):
        raise RuntimeError(f"invalid reference result on {board.fen()} {move}: {info!r}")
    if limit.depth is not None and info["depth"] != limit.depth and info["mate"] is None:
        raise RuntimeError(f"reference stopped at depth {info['depth']}, expected {limit.depth}")
    if limit.nodes is not None and info["nodes"] is None:
        raise RuntimeError("reference did not report nodes for its scored PV")
    return info | {"seconds": monotonic() - start}


def compare(before, after):
    gaps = [b['cp'] - a['cp'] if None not in (a['cp'], b['cp']) else None
            for a, b in zip(before, after, strict=True)]
    if None in gaps:
        label = 'mate'
    elif min(gaps) >= 25:
        label = 'gain'
    elif max(gaps) <= -25:
        label = 'loss'
    elif max(map(abs, gaps)) < 25:
        label = 'small'
    else:
        label = 'unstable'
    return dict(gaps=gaps, label=label)


def evaluate(i, root, config, lanes, contract):
    path = Path('records') / f'{i:05}.json'
    if path.exists():
        record = json.loads(path.read_text())
        if record['contract'] != contract or record['id'] != root['id']:
            raise ValueError(path)
        return record
    board = chess.Board(root['start_fen'])
    for token in root['history']:
        board.push_uci(token)
    if (board.fen(en_passant='fen') != root['fen'] or board.legal_moves.count() < 2
            or board.is_game_over(claim_draw=True)):
        raise ValueError(root['id'])
    runs = {key: search(config, root, margins) for key, margins in lanes.items()}
    for result in runs.values():
        board.parse_uci(result['move'])
    base = runs['base']
    moves = {r['move'] for r in runs.values() if r['depth'] == config['depth']}
    scores = {}
    if base['depth'] == config['depth'] and len(moves) > 1:
        with UciEngine(Path(config['stockfish']), {'Threads': 1, 'Hash': 64}) as engine:
            for uci in sorted(moves):
                scores[uci] = [reference_search(engine, board, board.turn, chess.engine.Limit(nodes=b), board.parse_uci(uci))
                               for b in (200000, 1000000)]
        for r in runs.values():
            if r['depth'] == config['depth'] and r['move'] != base['move']:
                r.update(compare(scores[base['move']], scores[r['move']]))
    record = dict(id=root['id'], phase=root['phase'], runs=runs, scores=scores, contract=contract)
    save(path, record)
    return record


def report(rows, lanes, config):
    target = config['depth']
    short = {k: [r['id'] for r in rows if r['runs'][k]['depth'] != target] for k in lanes}
    save(Path('short.json'), short)
    common = [r for r in rows if all(x['depth'] == target for x in r['runs'].values())]
    with open('summary.csv', 'w') as stream:
        writer = csv.writer(stream)
        writer.writerow('population lane n base_nodes nodes saved_pct low high median_pct fewer score_changes moves gain loss small unstable mate'.split())
        for key in lanes:
            if key == 'base':
                continue
            paired = [r for r in rows if r['runs']['base']['depth'] == r['runs'][key]['depth'] == target]
            groups = {'paired': paired, 'common': common}
            for phase in sorted({r['phase'] for r in rows}):
                groups[phase] = [r for r in paired if r['phase'] == phase]
            for group, subset in groups.items():
                n = len(subset)
                if not n:
                    writer.writerow([group, key, 0])
                    continue
                pairs = [(r['runs']['base'], r['runs'][key]) for r in subset]
                a, b = np.array([(u['nodes'], v['nodes']) for u, v in pairs], float).T
                rng = np.random.default_rng(config['bootstrap_seed'])
                w = rng.multinomial(n, [1/n]*n, 5000)
                ci = np.percentile(100*(1-(w@b)/(w@a)), [2.5, 97.5])
                labels = [v['label'] for u, v in pairs if u['move'] != v['move']]
                writer.writerow([group, key, n, int(a.sum()), int(b.sum()),
                                 round(100*(1-b.sum()/a.sum()), 3), *np.round(ci, 3),
                                 round(float(np.median(100*(1-b/a))), 3), int(sum(a>b)),
                                 sum(u['score'] != v['score'] for u, v in pairs), len(labels),
                                 *[labels.count(k) for k in ('gain','loss','small','unstable','mate')]])


def main():
    lock = open('sweep.lock', 'a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    cfg = json.loads(Path('config.json').read_text())
    roots = json.loads(Path('roots.json').read_text())['roots']
    for k in ['id', 'game_id', 'opening_id']:
        if len({r[k] for r in roots}) != len(roots):
            raise ValueError(f'duplicate {k}')
    for k in ['fen', 'start_fen']:
        if len({chess.Board(r[k]).epd() for r in roots}) != len(roots):
            raise ValueError(f'duplicate {k}')
    lanes = {'base': cfg['base'], 'candidate': cfg['candidate']}
    if len(cfg['grid']) != 5 or not roots:
        raise ValueError('expected five lists and nonempty roots')
    for i, values in enumerate(cfg['grid']):
        for m in values:
            trial = cfg['base'].copy()
            trial[i] = m
            lanes[f'd{i+1}_{m}'] = trial
    if (any(len(t) != 5 or any(type(m) != int or not 0 <= m <= 1000000 for m in t)
            for t in lanes.values()) or len(set(map(tuple, lanes.values()))) != len(lanes)):
        raise ValueError('invalid or duplicate tuple')
    paths = ['config.json', 'roots.json', __file__, cfg['probe'], cfg['weights'], cfg['stockfish']]
    receipt = dict(config=cfg, lanes=lanes, python=sys.version, numpy=np.__version__,
                   chess=chess.__version__, hashes={str(p):sha(p) for p in paths})
    path = Path('receipt.json')
    if path.exists() and json.loads(path.read_text()) != receipt:
        raise ValueError('run inputs changed')
    save(path, receipt)
    contract = sha(path)
    Path('records').mkdir(exist_ok=True)
    records = {}
    start = time.monotonic()
    with ThreadPoolExecutor(cfg['workers']) as pool:
        jobs = {pool.submit(evaluate, i, r, cfg, lanes, contract): i for i, r in enumerate(roots)}
        for j, job in enumerate(as_completed(jobs), 1):
            records[jobs[job]] = job.result()
            if j == 1 or j % 5 == 0 or j == len(roots):
                print(f"{j}/{len(roots)} roots, elapsed {time.monotonic()-start:.0f}s", flush=True)
    report([records[i] for i in range(len(roots))], lanes, cfg)
    print('Summary complete')


if __name__ == '__main__':
    main()
