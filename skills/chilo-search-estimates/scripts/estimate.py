#!/usr/bin/env python3
"""Read-only search-growth, SPRT-duration and match-runtime estimates (stdlib)."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import statistics

C = 800 / math.log(10)
METHOD_SOURCE = 'https://www.cantate.be/Fishtest/normalized_elo_practical.pdf'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def finite(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f'{label} must be a finite number')
    return value


def positive(value, label):
    if finite(value, label) <= 0:
        raise ValueError(f'{label} must be positive')
    return value


def integer(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f'{label} must be an integer >= {minimum}')
    return value


def read_json(path):
    return json.loads(Path(path).read_text())


def provenance(paths):
    return {str(Path(p).resolve()): sha(p) for p in paths}


def describe(values):
    if not values:
        return None
    ordered = sorted(values)
    return {'n': len(values), 'mean': statistics.mean(values), 'median': statistics.median(values),
            'p10': ordered[max(0, math.ceil(len(values) * .1) - 1)],
            'p90': ordered[max(0, math.ceil(len(values) * .9) - 1)],
            'min': ordered[0], 'max': ordered[-1]}


def sprt_duration(gain, elo0, elo1, alpha=.05, beta=.05):
    """Brownian SPRT first-passage approximation; result counts individual games."""
    for value, label in [(gain, 'gain'), (elo0, 'elo0'), (elo1, 'elo1'),
                         (alpha, 'alpha'), (beta, 'beta')]:
        finite(value, label)
    if elo1 <= elo0 or not 0 < alpha < 1 or not 0 < beta < 1 or alpha + beta >= 1:
        raise ValueError('require elo1 > elo0, alpha/beta in (0,1), alpha+beta < 1')
    lower = math.log(beta / (1 - alpha))
    upper = math.log((1 - beta) / alpha)
    a, b = -lower, upper
    gap = elo1 - elo0
    h = (2 * gain - elo0 - elo1) / gap
    variance_rate = (gap / C) ** 2
    if abs(h * (a + b)) < 1e-7:
        probability = a / (a + b)
        games = a * b / variance_rate
    else:
        if h > 0:
            probability = math.expm1(-h * a) / math.expm1(-h * (a + b))
        else:
            probability = math.exp(h * b) * math.expm1(h * a) / math.expm1(h * (a + b))
        drift = .5 * h * variance_rate
        games = (probability * upper + (1 - probability) * lower) / drift
    return {'assumed_normalized_elo': gain, 'expected_stopping_games': games,
            'estimated_h1_probability': probability, 'lower_llr_bound': lower, 'upper_llr_bound': upper}


def ordinary_to_normalized(gain, pair_variance):
    finite(gain, 'ordinary gain')
    if not 0 < positive(pair_variance, 'pair variance') <= .25:
        raise ValueError('pair variance must be in (0,.25] for pair-average scores 0..1')
    z = gain * math.log(10) / 400
    score = 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))
    return (score - .5) * C / math.sqrt(2 * pair_variance)


def runtime(reference, reference_nodes, target_nodes, games, workers=1):
    positive(reference_nodes, 'reference nodes')
    positive(target_nodes, 'target nodes')
    positive(games, 'games')
    integer(workers, 'workers', 1)
    elapsed = positive(reference['game_elapsed_ms'], 'summed game_elapsed_ms')
    played = integer(reference.get('games', reference.get('completed_games')), 'reference games', 1)
    if 'completed_games' in reference and reference['completed_games'] != played:
        raise ValueError('reference games/completed_games differ; resolve an incomplete pair before estimating')
    seconds = elapsed / 1000 / played
    target_seconds = seconds * target_nodes / reference_nodes
    return {'reference_seconds_per_game': seconds, 'projected_seconds_per_game': target_seconds,
            'games': games, 'workers': workers, 'projected_hours': target_seconds * games / workers / 3600,
            'assumptions': 'same per-worker throughput and game length; ideal concurrency scaling; excludes pauses/downtime'}


def manifests_compatible(low, high):
    """Verify available frozen manifests; report absent identity rather than invent it."""
    manifests = [Path(p).parent / 'manifest.json' for p in (low, high)]
    existing = [p for p in manifests if p.exists()]
    identities = []
    for path in existing:
        data = read_json(path)
        frozen = data.get('frozen_files', {})
        for name, expected in frozen.items():
            relative = Path(name)
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('manifest frozen paths must stay within its directory')
            if sha(path.parent / relative) != expected:
                raise ValueError(f'frozen file hash mismatch: {name}')
        identities.append({key: value for key, value in frozen.items() if key.startswith('artifacts/')})
    if len(existing) != 2:
        return {'status': 'unverified', 'reason': 'both adjacent manifest.json files are required for artifact comparison',
                'checked_manifests_sha256': provenance(existing)}
    if not identities[0] or identities[0] != identities[1]:
        raise ValueError('search artifacts differ or are unidentified between budgets')
    a, b = map(read_json, manifests)
    if a.get('source_commit') != b.get('source_commit') or not a.get('source_commit'):
        raise ValueError('source identities differ or are missing')
    return {'status': 'verified', 'source_commit': a['source_commit'], 'manifests_sha256': provenance(manifests),
            'scope': 'frozen artifact hashes; rows/policies and iteration prefixes checked separately'}


def branching(low_path, high_path, bootstrap=0, seed=20261114):
    integer(bootstrap, 'bootstrap')
    low = [json.loads(line) for line in Path(low_path).read_text().splitlines() if line.strip()]
    high = [json.loads(line) for line in Path(high_path).read_text().splitlines() if line.strip()]
    if not low or len(low) != len(high):
        raise ValueError('paired files must have equal nonzero row counts; no silent position intersection')
    compatibility = manifests_compatible(low_path, high_path)
    paired = []
    seen = set()
    budget_pairs = set()
    for a, b in zip(low, high):
        key = (a['index'], a['fen'], a['policy'])
        if key != (b['index'], b['fen'], b['policy']) or a['index'] in seen:
            raise ValueError('position order/identity/policy differs or position index is duplicated')
        seen.add(a['index'])
        da = integer(a['completed_depth'], 'completed depth', 1)
        db = integer(b['completed_depth'], 'completed depth', 1)
        na = positive(a['last_completed_iteration_nodes'], 'completed nodes')
        nb = positive(b['last_completed_iteration_nodes'], 'completed nodes')
        ba = integer(a['node_budget'], 'node budget', 1)
        bb = integer(b['node_budget'], 'node budget', 1)
        if bb <= ba or na > ba or nb > bb or db < da or nb < na:
            raise ValueError('inconsistent increasing budgets, depths or completed costs')
        budget_pairs.add((ba, bb))
        verified = False
        if 'iterations' in b:
            prefix = [row for row in b['iterations'] if row['depth'] == da]
            if len(prefix) != 1 or prefix[0]['nodes'] != na:
                raise ValueError('low-budget completed node count does not match the high-budget prefix')
            for field in ('score_kind', 'score'):
                if field in a and prefix[0].get(field) != a[field]:
                    raise ValueError('completed iteration score differs between budgets')
            verified = True
        gain = db - da
        if not gain and na != nb:
            raise ValueError('same completed depth has different costs; search conditions are not deterministic')
        paired.append({'index': a['index'], 'fen': a['fen'], 'policy': a['policy'],
                       'pieces': sum(c.isalpha() for c in a['fen'].split()[0]),
                       'depth_low': da, 'depth_high': db, 'depth_gain': gain,
                       'completed_nodes_low': na, 'completed_nodes_high': nb,
                       'cost_ebf': math.exp(math.log(nb / na) / gain) if gain else None,
                       'prefix_verified': verified})
    if len(budget_pairs) != 1:
        raise ValueError('each file must use one declared node budget')
    ba, bb = budget_pairs.pop()

    def summarize(rows):
        gains = [row['depth_gain'] for row in rows]
        costs = [row['cost_ebf'] for row in rows if row['cost_ebf'] is not None]
        mean_gain = statistics.mean(gains)
        exponent = math.log(bb / ba) / mean_gain if mean_gain else None
        return {'positions': len(rows), 'depth_low': describe([r['depth_low'] for r in rows]),
                'depth_high': describe([r['depth_high'] for r in rows]), 'depth_gain': describe(gains),
                'no_depth_gain': gains.count(0), 'prefixes_verified': sum(r['prefix_verified'] for r in rows),
                'cost_ebf_geomean': math.exp(statistics.mean(map(math.log, costs))) if costs else None,
                'cost_ebf_distribution': describe(costs),
                'budget_ebf': math.exp(exponent) if exponent is not None and exponent < 709 else None}

    summaries = {'all': summarize(paired)}
    for label, lo, hi in [('21-32_pieces', 21, 32), ('11-20_pieces', 11, 20), ('0-10_pieces', 0, 10)]:
        group = [r for r in paired if lo <= r['pieces'] <= hi]
        if group:
            summaries[label] = summarize(group)
    largest = max(paired, key=lambda r: r['depth_gain'])
    rest = [r for r in paired if r['index'] != largest['index']]
    logs = [math.log(r['cost_ebf']) for r in paired if r['cost_ebf'] is not None]
    interval = None
    if bootstrap and logs:
        rng = random.Random(seed)
        estimates = sorted(math.exp(statistics.mean(rng.choices(logs, k=len(logs)))) for _ in range(bootstrap))
        interval = [estimates[max(0, math.ceil(bootstrap * p) - 1)] for p in (.025, .975)]
    return {'node_budgets': [ba, bb], 'compatibility': compatibility, 'groups': summaries,
            'largest_depth_gain_case': largest,
            'sensitivity_without_largest_case': summarize(rest) if rest else None,
            'bootstrap_cost_ebf_interval95': interval, 'bootstrap_samples': bootstrap, 'seed': seed,
            'bootstrap_scope': 'exploratory position resampling; not a held-out strength test or between-policy comparison',
            'paired_records': paired, 'input_sha256': provenance([low_path, high_path]),
            'definitions': {'cost_ebf': 'geomean((N_high_completed/N_low_completed)^(1/depth_gain)) on advancing roots',
                            'budget_ebf': '(budget_high/budget_low)^(1/mean_paired_depth_gain), coarse integer-threshold estimate'}}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='mode', required=True)
    b = sub.add_parser('branching')
    b.add_argument('--low', type=Path, required=True)
    b.add_argument('--high', type=Path, required=True)
    b.add_argument('--bootstrap', type=int, default=0)
    b.add_argument('--seed', type=int, default=20261114)
    s = sub.add_parser('sprt')
    s.add_argument('--gain', type=float, action='append', required=True)
    s.add_argument('--gain-scale', choices=['ordinary', 'normalized'], required=True)
    s.add_argument('--elo0', type=float, required=True)
    s.add_argument('--elo1', type=float, required=True)
    s.add_argument('--alpha', type=float, default=.05)
    s.add_argument('--beta', type=float, default=.05)
    s.add_argument('--pair-variance', type=float)
    s.add_argument('--reference-results', type=Path)
    t = sub.add_parser('runtime')
    t.add_argument('--reference-results', type=Path, required=True)
    t.add_argument('--reference-nodes', type=int, required=True)
    t.add_argument('--target-nodes', type=int, required=True)
    t.add_argument('--games', type=int, required=True)
    t.add_argument('--workers', type=int, default=1)
    for command in (b, s, t):
        command.add_argument('--output', type=Path, help='Write a fresh JSON report; existing output is refused')
    a = p.parse_args(argv)
    try:
        if a.output and a.output.exists():
            raise ValueError('output already exists')
        if a.mode == 'branching':
            result = branching(a.low, a.high, a.bootstrap, a.seed)
        elif a.mode == 'runtime':
            result = runtime(read_json(a.reference_results), a.reference_nodes, a.target_nodes, a.games, a.workers)
            result['input_sha256'] = provenance([a.reference_results])
            result.update(reference_nodes=a.reference_nodes, target_nodes=a.target_nodes)
        else:
            reference = read_json(a.reference_results) if a.reference_results else {}
            variance = a.pair_variance if a.pair_variance is not None else reference.get('pair_score_variance')
            rows = []
            for gain in a.gain:
                normalized = ordinary_to_normalized(gain, variance) if a.gain_scale == 'ordinary' else gain
                rows.append({'assumed_gain': gain, 'gain_scale': a.gain_scale,
                             **sprt_duration(normalized, a.elo0, a.elo1, a.alpha, a.beta)})
            result = {'model': 'normalized', 'elo0': a.elo0, 'elo1': a.elo1, 'alpha': a.alpha, 'beta': a.beta,
                      'pair_variance_for_conversion': variance if a.gain_scale == 'ordinary' else None,
                      'scenarios': rows, 'method_source': METHOD_SOURCE,
                      'assumptions': 'Brownian approximation, uncapped stopping time; true gains and variance are hypothetical, not guaranteed H1 or a game cap',
                      'input_sha256': provenance([a.reference_results]) if a.reference_results else {}}
        result['calculator_sha256'] = sha(__file__)
        payload = json.dumps(result, indent=2, allow_nan=False) + '\n'
        if a.output:
            with a.output.open('x') as stream:
                stream.write(payload)
        print(payload, end='')
        return 0
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as error:
        p.exit(1, f'estimate failed: {error}\n')


if __name__ == '__main__':
    raise SystemExit(main())
