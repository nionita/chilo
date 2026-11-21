"""Repeat the original 200 depth-limited searches and verify TT parity."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

HERE = Path(__file__).resolve().parent


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def search(engine, weights, tables, fen, policy):
    options = {
        'LMR': 'log_quiet',
        'LMRPVPolicy': 'subtract_one_before_clip',
        'LMRPassedPawnPolicy': 'exclude_all',
        'QSPromotions': 'all',
        'SyzygySearchPolicy': policy,
        'SyzygyProbeLimit': 4 if policy == 'root_nnue' else 0,
    }
    if policy == 'root_nnue':
        options['SyzygyPath'] = tables
    commands = [f'setoption name {k} value {v}' for k, v in options.items()]
    commands += [f'position fen {fen}', 'go depth 12', 'quit']
    result = subprocess.run([engine, '--sync-search', '--weights', weights],
                            input='\n'.join(commands) + '\n', text=True,
                            capture_output=True, check=True, timeout=20)
    depths = {}
    bestmove = None
    ranking = None
    for line in result.stdout.splitlines():
        parts = line.split()
        if line.startswith('info depth ') and parts[2] in ('10', '12'):
            depths[parts[2]] = {
                'nodes': int(parts[parts.index('nodes') + 1]),
                'score': parts[parts.index('score') + 1:parts.index('score') + 3],
                'pv': parts[parts.index('pv') + 1:],
            }
            assert parts[parts.index('tbcutoffs') + 1] == '0'
        elif line.startswith('info string syzygyroot '):
            ranking = {'status': parts[3], **dict(zip(parts[4::2], map(int, parts[5::2])))}
        elif line.startswith('bestmove '):
            bestmove = parts[1]
    assert set(depths) == {'10', '12'} and bestmove, result.stdout
    return {'depths': depths, 'bestmove': bestmove, 'rank': ranking}


def verify_fixtures(args):
    path = HERE.parent/'syzygy-wdl-tree-filter'
    reference = [json.loads(line) for line in (path/'results.jsonl').read_text().splitlines()[1:]]
    replay = runpy.run_path(str(path/'replay.py'))['search']
    fixtures = {
        '752': '8/8/3R4/k1K5/4b3/8/8/8 w - - 0 71',
        '1257': '8/8/8/8/4k3/R7/8/3q1K2 w - - 25 81 moves f1g2',
    }
    for name, fen in fixtures.items():
        prior = next(r for r in reference if r['round'] == int(name) and
                     (name == '1257' or r['fixture'] == 'after_Kxa5'))
        result, _ = replay(args.engine, args.weights, args.tables, fen, 'root_nnue')
        assert result['admitted'] == prior['root_nnue']['admitted'], name
        print(json.dumps({'type': 'fixture', 'round': name, **result}, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('engine', 'weights', 'tables'):
        parser.add_argument('--' + key, required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps({'type': 'receipt', 'engine_sha256': sha(args.engine),
                      'weights_sha256': sha(args.weights), 'depths': [10, 12],
                      'tables_manifest_sha256': sha(args.tables/'SHA256SUMS')}), flush=True)
    verify_fixtures(args)
    cases = [json.loads(line) for line in (HERE/'before.jsonl').read_text().splitlines()]
    assert len(cases) == len({row['fen'] for row in cases}) == 200
    for i, row in enumerate(cases):
        fen = row['fen']
        policies = ('legacy', 'root_nnue')
        scores = {p: search(args.engine, args.weights, args.tables, fen, p)
                  for p in (policies if i % 2 else reversed(policies))}
        off, on = (scores[p] for p in policies)
        for depth in ('10', '12'):
            assert off['depths'][depth]['nodes'] == row['wdl_off']['nodes'+depth], fen
        assert off['bestmove'] == row['wdl_off']['bestmove'], fen
        assert on['rank'] == row['root_nnue']['rank'], fen
        if row['pieces'] > 4:
            assert on['rank']['status'] == 'unavailable'
        if on['rank']['allowed'] == on['rank']['admitted']:
            assert off['depths'] == on['depths'] and off['bestmove'] == on['bestmove'], fen
        print(json.dumps({'type': 'position', 'fen': fen, 'pieces': row['pieces'],
                          'wdl_off': off, 'root_nnue': on}, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
