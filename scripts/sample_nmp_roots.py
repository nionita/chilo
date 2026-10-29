#!/usr/bin/env python3
"""Uniform reservoirs of scored, non-mate real-game root occurrences."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import random
import re

import chess.pgn

SCORE = re.compile(r"^\s*([+-]?(?:\d+(?:\.\d+)?|[Mm]\d+)|#[+-]?\d+)\s*/")


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''): h.update(block)
    return h.hexdigest()


class Reservoir:
    def __init__(self, size, seed):
        self.size, self.rng, self.seen, self.items = size, random.Random(seed), 0, []

    def slot(self):
        self.seen += 1
        i = self.seen-1 if self.seen <= self.size else self.rng.randrange(self.seen)
        return i if i < self.size else None

    def put(self, i, record):
        if i == len(self.items): self.items.append(record)
        else: self.items[i] = record


def collect(source, size, seed):
    pools = {k: Reservoir(size, seed+i) for i,k in enumerate(('development','heldout'))}
    counts = collections.Counter()
    headers = {}
    game_index = 0

    class Visitor(chess.pgn.BaseVisitor):
        def begin_game(self):
            nonlocal game_index, headers
            game_index += 1
            headers = {}
            self.pending = None
            self.ply = 0

        def visit_header(self, name, value): headers[name] = value

        def end_headers(self):
            if headers.get('Result') not in ('1-0','0-1','1/2-1/2'):
                counts['unfinished_games'] += 1
                return chess.pgn.SKIP
            # Group by starting opening, keeping color-swapped pairs together.
            opening = headers.get('FEN', chess.STARTING_FEN)
            digest = hashlib.sha256(f'{seed}:{opening}'.encode()).digest()
            self.partition = 'heldout' if int.from_bytes(digest[:8],'big') % 5 == 0 else 'development'
            counts['games'] += 1

        def begin_variation(self): return chess.pgn.SKIP

        def finish_pending(self):
            if self.pending is not None: counts['unscored_or_malformed'] += 1
            self.pending = None

        def visit_move(self, board, move):
            self.finish_pending()
            self.ply += 1
            self.pending = (board, move)
            counts['root_occurrences'] += 1

        def visit_comment(self, comment):
            if self.pending is None: return
            match = SCORE.match(comment)
            if not match: return
            value = match.group(1)
            board, move = self.pending
            self.pending = None
            if 'm' in value.lower() or '#' in value:
                counts['mate_scored'] += 1
                return
            pool = pools[self.partition]
            i = pool.slot()
            counts['eligible'] += 1
            if i is None: return
            # PGN parser has pushed this move since visit_move; copy one frame
            # and undo ONLY in our copy to recover the searched root position.
            root = board.copy(stack=1)
            assert root.pop() == move
            pool.put(i, {'fen':root.fen(en_passant='fen'), 'game':game_index,
                         'ply':self.ply, 'played_move':move.uci(),
                         'recorded_mover_cp':round(float(value)*100),
                         'pieces':len(root.piece_map()), 'side_to_move':root.turn})

        def end_game(self): self.finish_pending()

        def handle_error(self, error): raise error

        def result(self): return True

    with source.open(encoding='utf-8') as f:
        while chess.pgn.read_game(f, Visitor=Visitor) is not None:
            if game_index % 5000 == 0:
                print(f'sampled games={game_index} eligible={counts["eligible"]}', flush=True)
    for key,pool in pools.items():
        if len(pool.items) != size: raise ValueError(f'not enough eligible roots for {key}')
        pool.items.sort(key=lambda r:(r['game'],r['ply']))
    return pools, dict(counts)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pgn', type=Path, required=True)
    p.add_argument('--output-dir', type=Path, required=True)
    p.add_argument('--positions', type=int, default=100, help='per partition')
    p.add_argument('--seed', type=int, default=20261029)
    a = p.parse_args()
    if a.positions < 1 or a.output_dir.exists(): p.error('positive size and fresh output directory required')
    before = sha(a.pgn)
    pools, counts = collect(a.pgn, a.positions, a.seed)
    if sha(a.pgn) != before: raise ValueError('source changed while sampling')
    a.output_dir.mkdir(parents=True)
    manifest = {'schema':'chilo.nmp_root_sample.v1','source':str(a.pgn.resolve()),
                'source_sha256':before,'seed':a.seed,'counts':counts,
                'sampling':'uniform eligible occurrences within opening-group partitions; no FEN dedup or phase balancing',
                'mate_filter':'recorded mover score only, frozen before candidate evaluation', 'partitions':{}}
    for key,pool in pools.items():
        path = a.output_dir/(key+'.fen')
        path.write_text(''.join(r['fen']+'\n' for r in pool.items))
        records = a.output_dir/(key+'.json')
        records.write_text(json.dumps(pool.items,indent=2)+'\n')
        manifest['partitions'][key] = {'eligible_occurrences':pool.seen,'positions':len(pool.items),
            'fen_sha256':sha(path),'records_sha256':sha(records),
            'piece_histogram':dict(collections.Counter(r['pieces'] for r in pool.items))}
    (a.output_dir/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest,indent=2))


if __name__ == '__main__': main()
