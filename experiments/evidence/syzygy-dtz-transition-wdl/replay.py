"""Check root DTZ with and without legacy WDL when the root is unranked."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import subprocess
from tempfile import TemporaryDirectory

import chess
import chess.syzygy

NODES = 480_000
SEED = 20261119
ROUND_752 = '8/8/3R4/k1K5/4b3/8/8/8 w - - 0 71'
ROUND_1257 = '8/8/8/8/4k3/R7/8/3q1K2 w - - 25 81 moves f1g2'
BOUNDARY = '8/8/8/8/4k3/R7/6K1/3q4 b - - 87 81'
WIN_CAPTURE = '8/8/6p1/5P1p/8/4K2k/8/8 b - - 0 64'
AVOID = '8/8/6R1/4kP2/6r1/8/4K3/8 w - - 0 59 moves e2f3'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def replay(args, fen, policy, tables):
    options = {
        'LMR': 'log_quiet', 'LMRPVPolicy': 'subtract_one_before_clip',
        'LMRPassedPawnPolicy': 'exclude_all', 'QSPromotions': 'all',
        'SyzygySearchPolicy': policy, 'SyzygyProbeLimit': 4 if tables else 0,
    }
    if tables:
        options['SyzygyPath'] = tables
    commands = [f'setoption name {k} value {v}' for k, v in options.items()]
    commands += [f'position fen {fen}', f'go nodes {NODES}', 'quit']
    run = subprocess.run([args.engine, '--weights', args.weights, '--sync-search'],
                         input='\n'.join(commands) + '\n', text=True, capture_output=True,
                         timeout=30, check=True)
    lines = run.stdout.splitlines()
    assert not any('info string invalid ' in line for line in lines), run.stdout
    iterations = [line for line in lines if line.startswith('info depth ')]
    fields = iterations[-1].split()
    result = {'bestmove': next(line.split()[1] for line in lines if line.startswith('bestmove ')),
              'score': fields[fields.index('score')+1:fields.index('score')+3],
              'pv': fields[fields.index('pv')+1:]}
    for key in ('nodes', 'depth', 'time', 'tbprobes', 'tbhits', 'tbcutoffs'):
        result[key] = int(fields[fields.index(key)+1])
    result['ranking'] = next((line for line in lines if line.startswith('info string syzygyroot ')), None)
    root_moves = [line for line in lines if line.startswith('info string syzygyrootmove ')]
    return result, ([re.sub(r' time \d+ nps \d+', '', line) for line in iterations],
                    result['bestmove'], root_moves)


def board_from_position(position):
    fen, _, history = position.partition(' moves ')
    board = chess.Board(fen)
    for move in history.split():
        board.push_uci(move)
    return board


def covered_pv_outcome(tb, position, pv):
    board = board_from_position(position)
    root_turn = board.turn
    for ply, move in enumerate(pv, 1):
        board.push_uci(move)
        if board.occupied.bit_count() > 4 or board.castling_rights:
            continue
        label = tb.get_wdl(board)
        if label is not None:
            return {'ply': ply, 'fen': board.fen(), 'halfmove': board.halfmove_clock,
                    'root_side_clock_zero_wdl': label if board.turn == root_turn else -label}
    return None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('engine', 'weights', 'tables', 'book'):
        p.add_argument('--' + key, required=True, type=Path)
    args = p.parse_args()
    rng = random.Random(SEED)
    rows = json.loads(args.book.read_text())
    sample = [row for n in (5, 6)
              for row in rng.sample([r for r in rows if r['pieces'] == n and r['group'] == 'transition'], 50)]
    rng.shuffle(sample)
    print(json.dumps({'type': 'receipt', 'seed': SEED, 'nodes': NODES,
                      'engine_sha256': sha(args.engine), 'weights_sha256': sha(args.weights),
                      'book_sha256': sha(args.book),
                      'tables_manifest_sha256': sha(args.tables/'SHA256SUMS')}), flush=True)
    fixtures = {}
    for name, fen in [('round_752', ROUND_752), ('round_1257', ROUND_1257)]:
        control, ref = replay(args, fen, 'root_dtz', args.tables)
        combined, actual = replay(args, fen, 'root_dtz_wdl', args.tables)
        assert actual == ref and combined['tbprobes'] == 0
        assert combined['ranking'] == control['ranking'] + ' interior_wdl 0'
        fixtures[name] = {'root_dtz': control, 'root_dtz_wdl': combined}

    for name, fen, expected in [('uncovered', WIN_CAPTURE, 'unavailable'),
                                ('clock_boundary', BOUNDARY, 'clock_boundary')]:
        control, reference = replay(args, fen, 'legacy', args.tables)
        combined, actual = replay(args, fen, 'root_dtz_wdl', args.tables)
        assert actual[:2] == reference[:2]
        assert combined['ranking'].split()[3] == expected and combined['ranking'].endswith('interior_wdl 1')
        fixtures[name] = {'legacy': control, 'root_dtz_wdl': combined}

    with TemporaryDirectory() as tmp:
        wdl_only = Path(tmp)
        for table in args.tables.glob('*.rtbw'):
            (wdl_only/table.name).symlink_to(table.resolve())
        control, reference = replay(args, ROUND_1257, 'legacy', wdl_only)
        combined, actual = replay(args, ROUND_1257, 'root_dtz_wdl', wdl_only)
        assert actual == reference and combined['ranking'].split()[3] == 'incomplete'
        assert combined['ranking'].endswith('interior_wdl 1')
        fixtures['missing_dtz'] = {'legacy': control, 'root_dtz_wdl': combined}

    control, reference = replay(args, ROUND_1257, 'legacy', None)
    combined, actual = replay(args, ROUND_1257, 'root_dtz_wdl', None)
    assert actual == reference and combined['ranking'].endswith('interior_wdl 0')
    fixtures['disabled'] = {'nnue': control, 'root_dtz_wdl': combined}

    with chess.syzygy.open_tablebase(args.tables, load_dtz=False) as tb:
        control, _ = replay(args, WIN_CAPTURE, 'root_dtz', args.tables)
        candidate = fixtures['uncovered']['root_dtz_wdl']
        board = chess.Board(WIN_CAPTURE)
        board.push_uci('g6f5')
        assert tb.probe_wdl(board) == -2
        assert candidate['bestmove'] == 'g6f5' and min(candidate['tbhits'], candidate['tbcutoffs']) > 0
        assert control['tbprobes'] == 0
        fixtures['uncovered']['root_dtz'] = control

        for move, expected in [('e5f5', 2), ('g4g6', 0)]:
            board = board_from_position(AVOID)
            board.push_uci(move)
            assert tb.probe_wdl(board) == expected
        avoids, _ = replay(args, AVOID, 'root_dtz_wdl', args.tables)
        assert avoids['bestmove'] != 'e5f5' and avoids['tbhits'] > 0
        fixtures['opponent_can_avoid'] = {'fen': AVOID, 'cooperative_capture': 'e5f5',
                                         'verified_drawing_reply': 'g4g6', 'root_dtz_wdl': avoids}
        print(json.dumps({'type': 'fixtures', 'checks': fixtures}), flush=True)

        for i, row in enumerate(sample):
            pair = ('root_dtz', 'root_dtz_wdl')
            compared = {}
            for policy in pair if i % 2 == 0 else reversed(pair):
                result, _ = replay(args, row['fen'], policy, args.tables)
                result['first_covered_pv'] = covered_pv_outcome(tb, row['fen'], result['pv'])
                assert result['ranking'].split()[3] == 'unavailable'
                if policy == 'root_dtz':
                    assert result['tbprobes'] == 0
                else:
                    assert result['ranking'].endswith('interior_wdl 1')
                compared[policy] = result
            print(json.dumps({'type': 'sample', 'fen': row['fen'], 'pieces': row['pieces'],
                              'source_game': row['source_game'], **compared}), flush=True)


if __name__ == '__main__':
    main()
