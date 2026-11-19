"""Reproduce the clock-aware root DTZ diagnostics."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import chess
import chess.syzygy

ROUND_752 = '8/8/3R4/k1K5/4b3/8/8/8 w - - 0 71'
ROUND_1257 = '8/8/8/8/4k3/R7/8/3q1K2 w - - 25 81 moves f1g2'
DRAW = '8/8/7R/5K2/8/7k/8/7q b - - 1 78'
LOSS = '7k/8/8/8/8/8/8/R1K5 b - - 0 1'
FIVE = '5R2/8/8/8/5pk1/2r5/5K2/8 w - - 10 166'
MATE_99 = '7k/8/5KQ1/8/8/8/8/8 w - - 99 1'
STALEMATE = '7k/5Q2/6K1/8/8/8/8/8 b - - 8 34'
REPETITION = ('7k/8/8/8/8/8/8/R1K5 w - - 0 1 '
              'moves c1d1 h8g8 d1c1 g8h8 c1d1 h8g8 d1c1')
PROMOTION = '7k/P7/8/8/8/8/8/K7 w - - 0 1'
EP = '7k/8/8/4Pp2/8/8/8/K7 w - f6 0 1'
BOUNDARY = '8/8/8/8/4k3/R7/6K1/3q4 b - - 87 81'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def search(args, fen, tables, enabled=True, nodes=5_000):
    options = {
        'LMR': 'log_quiet', 'LMRPVPolicy': 'subtract_one_before_clip',
        'LMRPassedPawnPolicy': 'exclude_all', 'QSPromotions': 'all',
        'SyzygySearchPolicy': 'root_dtz' if enabled else 'legacy',
        'SyzygyProbeLimit': 4 if enabled else 0,
    }
    if enabled:
        options['SyzygyPath'] = tables
    commands = [f'setoption name {k} value {v}' for k, v in options.items()]
    commands += [f'position fen {fen}', f'go nodes {nodes}', 'quit']
    run = subprocess.run([args.engine, '--weights', args.weights, '--sync-search'],
                         input='\n'.join(commands) + '\n', text=True, capture_output=True,
                         check=True, timeout=20)
    lines = run.stdout.splitlines()
    assert not any('info string invalid ' in line for line in lines), run.stdout
    result = {'fen': fen, 'nodes_limit': nodes, 'moves': {}}
    iterations = []
    for line in lines:
        fields = line.split()
        if line.startswith('info string syzygyroot '):
            result['status'] = fields[3]
            result.update(zip(fields[4::2], map(int, fields[5::2])))
        if line.startswith('info string syzygyrootmove '):
            result['moves'][fields[3]] = dict(zip(fields[4::2], fields[5::2]))
        if line.startswith('info depth '):
            assert int(fields[fields.index('tbcutoffs')+1]) == 0, line
            iterations.append(re.sub(r' time \d+ nps \d+', '', line))
        if line.startswith('bestmove '):
            result['bestmove'] = fields[1]
    assert 'bestmove' in result, run.stdout
    if result.get('status') == 'ranked':
        admitted = [row for row in result['moves'].values() if row['admitted'] == '1']
        assert len(admitted) == result['admitted'] and all(int(row['outcome']) == result['selected']
                                                          for row in admitted)
        assert result['moves'][result['bestmove']]['admitted'] == '1'
        if result['selected'] == 1:
            fastest = min(int(row['dtz']) for row in result['moves'].values() if row['outcome'] == '1')
            assert all(int(row['dtz']) == fastest for row in admitted)
    result['last_completed_iteration'] = iterations[-1] if iterations else None
    return result, iterations


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('engine', 'weights', 'tables'):
        p.add_argument('--' + key, required=True, type=Path)
    args = p.parse_args()
    manifest = args.tables/'SHA256SUMS'
    table_files = {}
    for line in manifest.read_text().splitlines():
        checksum, name = line.split('  ', 1)
        assert sha(args.tables/name) == checksum
        table_files[name] = checksum
    fixtures = {
        'round_752': ROUND_752,
        'round_752_mirror': chess.Board(ROUND_752).mirror().fen(),
        'round_1257': ROUND_1257,
        'drawn': DRAW,
        'lost': LOSS,
        'uncovered_five': FIVE,
        'mate_at_clock_100': MATE_99,
        'fifty_move_draw': LOSS.replace('0 1', '99 1'),
        'clock_boundary': BOUNDARY,
        'stalemate': STALEMATE,
        'repetition': REPETITION,
        'promotion': PROMOTION,
        'en_passant': EP,
    }
    results = {}
    for name, fen in fixtures.items():
        candidate, lines = search(args, fen, args.tables, nodes=480_000 if name.startswith('round_') else 5_000)
        results[name] = candidate
        if candidate.get('status') in ('unavailable', 'clock_boundary'):
            control, reference = search(args, fen, args.tables, False, nodes=candidate['nodes_limit'])
            assert reference == lines and control['bestmove'] == candidate['bestmove'], name
    assert results['round_752']['selected'] == results['round_752_mirror']['selected'] == 1
    assert results['round_752']['moves']['c5d4']['admitted'] == '0'
    q = results['round_1257']['moves']
    assert q['d1d2']['dtz'] == '13' and q['d1e2']['dtz'] == '25'
    assert q['d1d2']['admitted'] == '1' and q['d1e2']['admitted'] == '0'
    assert results['drawn']['bestmove'] == 'h3g2'
    assert results['lost']['selected'] == -1 and results['lost']['admitted'] == results['lost']['allowed']
    assert results['uncovered_five']['status'] == 'unavailable'
    assert results['mate_at_clock_100']['moves']['g6g7']['source'] == 'mate'
    assert results['mate_at_clock_100']['moves']['g6g7']['dtz'] == '1'
    assert results['fifty_move_draw']['moves']['h8g8']['source'] == 'fifty_move'
    assert results['clock_boundary']['status'] == 'clock_boundary'
    assert results['stalemate']['status'] == 'terminal' and results['stalemate']['bestmove'] == '0000'
    rep = results['repetition']['moves']['g8h8']
    assert rep['table'] == 'loss' and rep['source'] == 'repetition' and rep['admitted'] == '1'
    promotions = results['promotion']['moves']
    assert all('a7a8'+piece in promotions for piece in 'qrbn')
    assert all(promotions['a7a8'+piece]['dtz'] == '1' and
               promotions['a7a8'+piece]['admitted'] == '1' for piece in 'qr')
    assert 'e5f6' in results['en_passant']['moves']
    tiny, iterations = search(args, ROUND_1257, args.tables, nodes=1)
    assert tiny['status'] == 'ranked' and not iterations
    results['one_node'] = tiny
    with TemporaryDirectory() as tmp:
        wdl_only = Path(tmp)
        for table in args.tables.glob('*.rtbw'):
            (wdl_only/table.name).symlink_to(table.resolve())
        incomplete, lines = search(args, ROUND_1257, wdl_only)
        control, reference = search(args, ROUND_1257, args.tables, False)
        assert incomplete['status'] == 'incomplete'
        assert lines == reference and incomplete['bestmove'] == control['bestmove']
        results['missing_dtz'] = incomplete
    checked_distances = 0
    with chess.syzygy.open_tablebase(args.tables) as tb:
        for name in ('round_752', 'round_752_mirror', 'round_1257', 'promotion', 'en_passant'):
            row = results[name]
            fen, _, history = row['fen'].partition(' moves ')
            board = chess.Board(fen)
            for move in history.split():
                board.push_uci(move)
            assert set(row['moves']) == {m.uci() for m in board.legal_moves}, name
            for move, info in row['moves'].items():
                board.push_uci(move)
                if board.is_checkmate():
                    expected = 1
                elif board.halfmove_clock == 0:
                    expected = {-2: 1, -1: 101, 0: 0, 1: 101, 2: 1}[tb.probe_wdl(board)]
                else:
                    distance = tb.probe_dtz(board)
                    expected = abs(distance) + 1 if distance else 0
                assert int(info['dtz']) == expected, (name, move, expected, info)
                board.pop()
                checked_distances += 1
    print(json.dumps({'engine_sha256': sha(args.engine), 'weights_sha256': sha(args.weights),
                      'table_manifest_sha256': sha(manifest), 'tables': table_files,
                      'independently_checked_distances': checked_distances, 'results': results}, indent=2))


if __name__ == '__main__':
    main()
