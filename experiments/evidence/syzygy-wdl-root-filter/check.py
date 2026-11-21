"""Verify real WDL root rankings and replay the two timed-match positions."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import chess
import chess.syzygy

WDL_752 = '8/8/3R4/k1K5/4b3/8/8/8 w - - 0 71'
WDL_1257 = '8/8/8/8/4k3/R7/8/3q1K2 w - - 25 81 moves f1g2'
DRAW = '8/8/7R/5K2/8/7k/8/7q b - - 1 78'
FIVE = '5R2/8/8/8/5pk1/2r5/5K2/8 w - - 10 166'
MATE_99 = '7k/8/5KQ1/8/8/8/8/8 w - - 99 1'
LOSS_99 = '7k/8/8/8/8/8/8/R1K5 b - - 99 1'
REPETITION = ('7k/8/8/8/8/8/8/R1K5 w - - 0 1 '
              'moves c1d1 h8g8 d1c1 g8h8 c1d1 h8g8 d1c1')
PROMOTION = '7k/P7/8/8/8/8/8/K7 w - - 0 1'
EP = '7k/8/8/4Pp2/8/8/8/K7 w - f6 0 1'


def replay(engine, weights, tables, fen, enabled=None, nodes=480_000):
    options = {
        'LMR': 'log_quiet',
        'LMRPVPolicy': 'subtract_one_before_clip',
        'LMRPassedPawnPolicy': 'exclude_all',
        'QSPromotions': 'all',
        'SyzygyProbeLimit': 4,
        'SyzygyPath': str(tables),
    }
    if enabled is not None:
        options['SyzygyRootFilter'] = 'true' if enabled else 'false'
    commands = [f'setoption name {k} value {v}' for k, v in options.items()]
    commands += [f'position fen {fen}', f'go nodes {nodes}', 'quit']
    run = subprocess.run([engine, '--weights', weights, '--sync-search'],
                         input='\n'.join(commands)+'\n', text=True, capture_output=True,
                         check=True, timeout=20)
    out = {'moves': {}, 'iterations': []}
    for line in run.stdout.splitlines():
        parts = line.split()
        if line.startswith('info string syzygyroot '):
            out['status'] = parts[3]
            out.update(zip(parts[4::2], map(int, parts[5::2])))
        if line.startswith('info string syzygyrootmove '):
            out['moves'][parts[3]] = dict(zip(parts[4::2], parts[5::2]))
        if line.startswith('info depth '):
            out['iterations'].append(re.sub(r' time \d+ nps \d+', '', line))
        if line.startswith('bestmove '):
            out['bestmove'] = parts[1]
    assert 'bestmove' in out, run.stdout
    if out.get('status') == 'ranked':
        assert out['bestmove'] in out['moves'] and out['moves'][out['bestmove']]['admitted'] == '1', out
        assert sum(row['admitted'] == '1' for row in out['moves'].values()) == out['admitted'], out
    return out


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('engine', 'reference-engine', 'weights', 'tables'):
        parser.add_argument('--'+key, required=True, type=Path)
    args = parser.parse_args()
    fixtures = {
        'round_752': WDL_752,
        'round_752_mirror': chess.Board(WDL_752).mirror().fen(),
        'round_1257': WDL_1257,
        'drawable': DRAW,
        'uncovered_five': FIVE,
        'mate_at_clock_100': MATE_99,
        'draw_at_clock_100': LOSS_99,
        'lost': LOSS_99.replace('99 1', '0 1'),
        'third_occurrence': REPETITION,
        'second_occurrence': REPETITION.rsplit(' ', 4)[0],
        'promotion': PROMOTION,
        'en_passant': EP,
    }
    results = {}
    for name, fen in fixtures.items():
        result = replay(args.engine, args.weights, args.tables, fen, True,
                        480_000 if name.startswith('round_') else 5_000)
        results[name] = dict(fen=fen, **result)
    for name, bad, good in [('round_752', 'c5d4', 'd6f6'),
                            ('round_752_mirror', 'c4d5', 'd3f3')]:
        moves = results[name]['moves']
        assert moves[bad]['admitted'] == '0' and moves[good]['admitted'] == '1', results[name]
    assert all(results['round_1257']['moves'][m]['admitted'] == '1' for m in ('d1e2', 'd1d2'))
    assert results['drawable']['bestmove'] == 'h3g2'
    assert results['lost']['selected'] == -1 and results['lost']['admitted'] == results['lost']['legal']
    assert any(chess.Board(FIVE).is_capture(m) for m in chess.Board(FIVE).legal_moves)
    assert results['uncovered_five']['status'] == 'unavailable'
    assert results['mate_at_clock_100']['moves']['g6g7']['source'] == 'mate'
    assert results['draw_at_clock_100']['selected'] == 0
    assert results['draw_at_clock_100']['moves']['h8g8']['source'] == 'fifty_move'
    second = results['second_occurrence']['moves']['g8h8']
    assert second['theoretical'] == 'loss' and second['source'] == 'theoretical'
    rep = results['third_occurrence']['moves']['g8h8']
    assert rep['theoretical'] == 'loss' and rep['source'] == 'repetition' and rep['admitted'] == '1'
    assert all('a7a8'+p in results['promotion']['moves'] for p in 'qrbn')
    assert 'e5f6' in results['en_passant']['moves']

    tiny = replay(args.engine, args.weights, args.tables, WDL_752, True, 1)
    assert tiny['moves'][tiny['bestmove']]['admitted'] == '1' and not tiny['iterations']
    results['one_node'] = dict(fen=WDL_752, **tiny)

    with TemporaryDirectory() as folder:
        only = Path(folder)
        # Keep the library's detected limit at four while omitting KQvKR.
        present = {'KRvK.rtbw', 'KBBvK.rtbw'}
        for name in present:
            (only/name).symlink_to((args.tables/name).resolve())
        incomplete = replay(args.engine, args.weights, only, WDL_1257, True, 5_000)
        assert incomplete['status'] == 'incomplete' and incomplete['admitted'] == incomplete['legal']
        results['incomplete'] = dict(fen=WDL_1257, **incomplete)
        for f in args.tables.glob('*.rtbw'):
            if f.name not in present:
                (only/f.name).symlink_to(f.resolve())
        for name in ('round_752', 'round_1257', 'promotion', 'en_passant'):
            wdl_only = replay(args.engine, args.weights, only, fixtures[name], True, 5_000)
            assert wdl_only['moves'] == results[name]['moves'], name

    # Independent move and rank cross-check. The root probe reports the
    # mover's theoretical outcome, so negate the child's side-to-move WDL.
    ranks = {-2: 'loss', -1: 'blessed_loss', 0: 'draw', 1: 'cursed_win', 2: 'win'}
    validated_ranks = 0
    with chess.syzygy.open_tablebase(args.tables, load_dtz=False) as tb:
        for name, result in results.items():
            if result.get('status') != 'ranked':
                continue
            fen, _, history = result['fen'].partition(' moves ')
            board = chess.Board(fen)
            for move in history.split():
                board.push_uci(move)
            assert set(result['moves']) == {m.uci() for m in board.legal_moves}, name
            for move, row in result['moves'].items():
                board.push_uci(move)
                assert row['theoretical'] == ranks[-tb.probe_wdl(board)], (name, move, row)
                validated_ranks += 1
                board.pop()

    controls = {}
    for name in ('round_752', 'round_1257', 'uncovered_five'):
        fen = fixtures[name]
        reference = replay(args.reference_engine, args.weights, args.tables, fen)
        disabled = replay(args.engine, args.weights, args.tables, fen, False)
        assert disabled == reference, name
        controls[name] = reference

    for entry in (*results.values(), *controls.values()):
        iterations = entry.pop('iterations')
        entry['last_completed_iteration'] = iterations[-1] if iterations else None
    print(json.dumps({'engine_sha256': sha(args.engine),
                      'independently_verified_ranks': validated_ranks,
                      'reference_sha256': sha(args.reference_engine),
                      'weights_sha256': sha(args.weights),
                      'tables_manifest_sha256': sha(args.tables/'SHA256SUMS'),
                      'results': results, 'parity_controls': controls}, indent=2))


if __name__ == '__main__':
    main()
