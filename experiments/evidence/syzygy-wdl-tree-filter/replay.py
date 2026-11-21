"""Match the root-only and full-tree NNUE WDL policies at equal node budgets."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import chess
import chess.syzygy

NODES = 480_000
COUNTERS = ('tbrankattempts', 'tbrankcomplete', 'tbrankfallbacks', 'tbmovesexcluded')


def search(engine, weights, tables, position, policy=None, root_filter=False, nodes=NODES):
    opts = {
        'LMR': 'log_quiet', 'LMRPVPolicy': 'subtract_one_before_clip',
        'LMRPassedPawnPolicy': 'exclude_all', 'QSPromotions': 'all',
        'SyzygyProbeLimit': 4, 'SyzygyPath': str(tables),
        'SyzygyRootFilter': str(root_filter).lower(),
    }
    if policy is not None:
        opts['SyzygySearchPolicy'] = policy
    commands = [f'setoption name {k} value {v}' for k, v in opts.items()]
    commands += [f'position fen {position}', f'go nodes {nodes}', 'quit']
    run = subprocess.run([engine, '--weights', weights, '--sync-search'],
                         input='\n'.join(commands) + '\n', text=True,
                         capture_output=True, check=True, timeout=120)
    lines = run.stdout.splitlines()
    iterations = [line for line in lines if line.startswith('info depth ')]
    fields = iterations[-1].split()
    root = next((line for line in lines if line.startswith('info string syzygyroot ')), None)
    ranking = [line for line in lines if line.startswith('info string syzygyrootmove ')]
    moves = {line.split()[3]: line.endswith('admitted 1') for line in ranking}
    best = next(line.split()[1] for line in lines if line.startswith('bestmove '))
    if moves:
        assert moves[best]
    result = {
        'bestmove': best,
        'score': fields[fields.index('score')+1:fields.index('score')+3],
        'pv': fields[fields.index('pv')+1:],
        'root_ranking': root,
        'admitted': [move for move, admitted in moves.items() if admitted],
    }
    for key in ('nodes', 'depth', 'time', 'tbcutoffs', *COUNTERS):
        result[key] = int(fields[fields.index(key)+1]) if key in fields else 0
    deterministic = [re.sub(r' time \d+ nps \d+', '', line) for line in iterations]
    return result, (deterministic, best, root, ranking)


def dtz(tb, fen, uci):
    board = chess.Board(fen)
    board.push_uci(uci)
    if board.occupied.bit_count() > 4:
        return None
    value = tb.get_dtz(board)
    return None if value is None else -value


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('engine', 'reference-engine', 'weights', 'tables'):
        p.add_argument('--' + key, required=True, type=Path)
    args = p.parse_args()
    rows = [json.loads(line) for line in Path(__file__).with_name('cases.jsonl').read_text().splitlines()]
    assert len(rows) == len({r['round'] for r in rows}) == 30
    rows.insert(0, {'round': 752, 'fixture': 'after_Kxa5', 'start_fen': '8/8/3R4/k1K5/4b3/8/8/8 w - - 0 71',
                    'divergence_fen': '8/8/3R4/k1K5/4b3/8/8/8 w - - 0 71', 'common_moves': []})
    def run(position, *extra, **kw):
        return search(args.engine, args.weights, args.tables, position, *extra, **kw)
    for row in (r for r in rows if r.get('fixture') == 'after_Kxa5' or r['round'] == 1257):
        position = row['divergence_fen']
        for root_filter in (False, True):
            _, ref = search(args.reference_engine, args.weights, args.tables,
                            position, root_filter=root_filter)
            _, actual = run(position, 'legacy', root_filter)
            assert ref == actual, (row['round'], root_filter)
    with TemporaryDirectory() as tmp:
        partial = Path(tmp)
        for name in ('KRvK.rtbw', 'KBBvK.rtbw'):
            (partial/name).symlink_to((args.tables/name).resolve())
        fallback, _ = search(args.engine, args.weights, partial, rows[0]['start_fen'],
                             'tree_nnue', nodes=5_000)
        assert ' incomplete ' in fallback['root_ranking']
        assert fallback['tbrankfallbacks'] > 0 and fallback['tbcutoffs'] == 0
    print(json.dumps({'type': 'receipt', 'engine_sha256': sha(args.engine),
                      'reference_sha256': sha(args.reference_engine),
                      'weights_sha256': sha(args.weights), 'nodes': NODES,
                      'tables_manifest_sha256': sha(args.tables/'SHA256SUMS'),
                      'legacy_parity_comparisons': 4, 'partial_table_fixture': fallback}), flush=True)
    with chess.syzygy.open_tablebase(args.tables) as tb:
        for i, row in enumerate(rows):
            position = row['start_fen']
            if row['common_moves']:
                position += ' moves ' + ' '.join(row['common_moves'])
            policies = ('root_nnue', 'tree_nnue')
            results = {}
            for policy in policies if i % 2 == 0 else reversed(policies):
                r, _ = run(position, policy)
                assert r['tbcutoffs'] == 0
                r['child_dtz_at_clock_zero'] = dtz(tb, row['divergence_fen'], r['bestmove'])
                results[policy] = r
            a, b = (results[k] for k in policies)
            assert a['tbrankattempts'] == 0 and a['admitted'] == b['admitted']
            if row.get('fixture') == 'after_Kxa5':
                assert 'd6f6' in b['admitted'] and 'c5d4' not in b['admitted']
            if row['round'] == 1257:
                assert {'d1e2', 'd1d2'}.issubset(b['admitted'])
            print(json.dumps({'round': row['round'], 'fixture': row.get('fixture', 'first_divergence'),
                              **results}, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
