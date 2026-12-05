#!/usr/bin/env python3
"""Build and freeze a profile comparison without starting a match (Linux AVX2)."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True

from build_futility_variants import build_command, require_margins, sha256_file, verify_version, VariantBuildError
from run_fastchess_sprt import normalize_fen_opening_line

REPO = Path(__file__).resolve().parents[1]
# This order matches CHILO_PIECE_VALUE_PROFILE in search.cpp.
PIECE_VALUE_TABLES = (
    (100, 330, 330, 500, 900),
    (185, 735, 784, 1010, 1497),
    (185, 760, 760, 1010, 1497),
)


def piece_values(profile):
    # Profiles from before pve adoption used the classic table.
    values = profile['search'].get('piece_values', list(PIECE_VALUE_TABLES[0]))
    if (not isinstance(values, list) or any(type(value) is not int for value in values)
            or tuple(values) not in PIECE_VALUE_TABLES):
        raise ValueError('unsupported piece_values table')
    return tuple(values)


def piece_values_diagnostic(profile):
    return 'info string piece_values ' + ' '.join(map(str, piece_values(profile)))


def run(command, **kwargs):
    return subprocess.check_output(command, text=True, **kwargs).strip()


def load_profile(path, weights_hash, source):
    profile = json.loads(path.read_text())
    if profile.get('schema') != 'chilo.search_profile_spec.v1':
        raise ValueError('unsupported profile schema')
    if not isinstance(profile.get('id'), str) or not re.fullmatch(r'[A-Za-z0-9_-]+', profile['id']):
        raise ValueError('invalid profile id')
    allowed = {'schema', 'id', 'kind', 'source_ref', 'implementation_minimum_commit', 'adopted_on',
               'status', 'search', 'required_compile_defines', 'network', 'configuration_support', 'evidence'}
    if set(profile) - allowed:
        raise ValueError('unsupported profile fields')
    search = profile['search']
    expected = {'lmr_scheme', 'futility_margins', 'futility_margins_indexing',
                'reverse_futility_enabled', 'nmp_scheme'}
    optional = {'lmr_passed_pawn_policy', 'lmr_pv_policy', 'nmp_parameters', 'qs_promotion_policy',
                'rule50_eval_damping', 'qs_frontier_checks', 'check_extension_policy',
                'check_extensions', 'partial_root_result', 'lmr_depth_scaling', 'piece_values'}
    if not expected <= set(search) <= expected | optional:
        raise ValueError('unsupported or missing search settings')
    if (search['lmr_scheme'] != 'log_quiet' or
        search['futility_margins_indexing'] != 'depth_1_first' or
        search['reverse_futility_enabled'] is not False):
        raise ValueError('unsupported search settings')
    nmp_settings(profile)
    policy_values(profile)
    checking_values(profile)
    partial_root_result(profile)
    lmr_depth_scaling(profile)
    piece_values(profile)
    margins = require_margins(search['futility_margins'], 'futility_margins')
    if max(margins) > 1000000:
        raise ValueError('futility margin exceeds 1000000')
    nmp_compile_defines(profile)
    if profile['network']['sha256'] != weights_hash:
        raise ValueError('network hash does not match profile')
    subprocess.run(['git', 'merge-base', '--is-ancestor', profile['implementation_minimum_commit'], source],
                   cwd=REPO, check=True, capture_output=True)
    # Keep the provenance reference distinct from the current implementation source.
    run(['git', 'rev-parse', '--verify', profile['source_ref'] + '^{commit}'], cwd=REPO)
    return profile


def read_book(path, pairs):
    """v1 accepts plain four/six-field FEN, shared by both existing runners."""
    seen = set()
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        fields = line.split()
        if len(fields) not in (4, 6):
            raise ValueError(f'expected plain FEN at line {number}')
        ranks = fields[0].split('/')
        if len(ranks) != 8 or any(not re.fullmatch(r'[prnbqkPRNBQK1-8]+', rank) or
                sum(int(c) if c.isdigit() else 1 for c in rank) != 8 for rank in ranks):
            raise ValueError(f'invalid FEN board at line {number}')
        if fields[0].count('K') != 1 or fields[0].count('k') != 1:
            raise ValueError(f'FEN must contain both kings at line {number}')
        if (not re.fullmatch(r'-|K?Q?k?q?', fields[2]) or
                not re.fullmatch(r'-|[a-h][36]', fields[3])):
            raise ValueError(f'invalid FEN castling/en-passant at line {number}')
        normalized = normalize_fen_opening_line(line, path, number)
        if normalized in seen:
            raise ValueError(f'duplicate opening at line {number}')
        # Do not silently clamp counters in a new frozen contract.
        fields = line.split()
        if len(fields) == 6 and (int(fields[4]) < 0 or int(fields[5]) < 1):
            raise ValueError(f'invalid opening counters at line {number}')
        seen.add(normalized)
    if len(seen) < pairs:
        raise ValueError(f'insufficient openings: {len(seen)} entries for {pairs} pairs')
    return len(seen)


def build_plan(profile, source, compiler, output, cloud):
    if cloud and profile['search']['nmp_scheme'] != 'legacy':
        raise ValueError('gated_dynamic NMP requires local-timed; selfplay has no per-player NMP selection')
    identity = {'source': source, 'compiler': compiler, 'margins': profile['search']['futility_margins'],
                'defines': {**nmp_compile_defines(profile), 'CHILO_PIECE_VALUE_PROFILE':
                            PIECE_VALUE_TABLES.index(piece_values(profile))}, 'avx2': True,
                'rfp_enabled': False, 'rfp_tt_nonlinear': False}
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:24]
    # Reuse the existing depth-one-first compiler helper.
    manifest = {'base_version': 'profile', 'build_root': REPO / 'build' / 'search-profiles' / key}
    variant = {'code': 'engine', 'margins': identity['margins']}
    command = build_command(variant, manifest)
    command[2] += ''.join(f' -D{key}={value}' for key, value in sorted(identity['defines'].items()))
    command[2] += ' -DCHILO_RFP_ENABLED=0 -DCHILO_RFP_TT_NONLINEAR=0'
    command.insert(1, 'CXX=' + compiler['path'])
    command.insert(1, '-j1')
    target = Path(command[-1])
    if cloud:
        command.append(str(target.with_name('selfplay_collect')))
    return {'key': key, 'identity': identity, 'command': command, 'target': str(target),
            'binary': str(output / 'engines' / key / 'chilo'),
            'collector': str(output / 'engines' / key / 'selfplay_collect')}


def nmp_settings(profile):
    """Only the existing three-parameter gated/dynamic shape is selectable."""
    search = profile['search']
    scheme = search['nmp_scheme']
    if scheme == 'legacy':
        if 'nmp_parameters' in search:
            raise ValueError('legacy NMP does not accept nmp_parameters')
        return {'scheme': scheme}
    if scheme != 'gated_dynamic':
        raise ValueError('unsupported NMP scheme')
    values = search.get('nmp_parameters')
    limits = {'eval_offset': (-1000000, 1000000), 'eval_depth_multiplier': (0, 1000000),
              'reduction_base': (1, 64)}
    if not isinstance(values, dict) or set(values) != set(limits):
        raise ValueError('gated_dynamic NMP requires exactly three nmp_parameters')
    for key, (low, high) in limits.items():
        if type(values[key]) is not int or not low <= values[key] <= high:
            raise ValueError(f'invalid NMP parameter: {key}')
    return {'scheme': scheme, **{key: values[key] for key in limits}, 'min_beta': -2000,
            'reduction_depth_divisor': 4, 'reduction_eval_divisor': 512}


def nmp_compile_defines(profile):
    settings = nmp_settings(profile)
    enabled = int(settings['scheme'] == 'gated_dynamic')
    required = profile.get('required_compile_defines')
    if (not isinstance(required, dict) or set(required) != {'CHILO_NMP_GATED_DYNAMIC'} or
        type(required['CHILO_NMP_GATED_DYNAMIC']) is not int or
        required['CHILO_NMP_GATED_DYNAMIC'] != enabled):
        raise ValueError('unsupported or inconsistent compile overrides')
    defines = {'CHILO_NMP_GATED_DYNAMIC': enabled}
    if enabled:
        defines.update({'CHILO_NMP_' + key.upper(): value
                        for key, value in settings.items() if key != 'scheme'})
    return defines


def nmp_diagnostic(profile):
    settings = nmp_settings(profile)
    return 'info string NMP ' + settings['scheme'] + ''.join(
        f' {key} {value}' for key, value in settings.items() if key != 'scheme')


def policy_values(profile):
    search = profile['search']
    if type(search.get('rule50_eval_damping', False)) is not bool:
        raise ValueError('rule50_eval_damping must be boolean')
    qs = search.get('qs_promotion_policy', 'all')
    if qs != 'all':
        raise ValueError('unsupported QS promotion policy')
    pawn = search.get('lmr_passed_pawn_policy', 'exclude_all')
    if pawn != 'exclude_all':
        raise ValueError('unsupported LMR passed-pawn policy')
    pv = search.get('lmr_pv_policy')
    if pv != 'subtract_one_before_clip':
        raise ValueError('lmr_pv_policy must explicitly select subtract_one_before_clip. '
                         'Use the original executable and runner for historical profiles.')
    return {'qs_promotion_policy': qs, 'lmr_passed_pawn_policy': pawn, 'lmr_pv_policy': pv}

def checking_values(profile):
    search = profile['search']
    frontier = search.get('qs_frontier_checks', False)
    if type(frontier) is not bool:
        raise ValueError('qs_frontier_checks must be boolean')
    if 'check_extensions' in search or search.get('check_extension_policy') != 'nonnegative_see':
        raise ValueError('check_extension_policy must be nonnegative_see for new preparations. '
                         'Use the original executable and runner for historical profiles.')
    return {'qs_frontier_checks': frontier, 'check_extension_policy': 'nonnegative_see'}


def checking_diagnostic(profile):
    return 'info string checking' + ''.join(
        f' {key} {str(value).lower()}' for key, value in checking_values(profile).items())



def partial_root_result(profile):
    # Profiles frozen before adoption used the last completed iteration.
    enabled = profile['search'].get('partial_root_result', False)
    if type(enabled) is not bool:
        raise ValueError('partial_root_result must be boolean')
    return enabled



def lmr_depth_scaling(profile):
    setting = profile['search'].get('lmr_depth_scaling', {'coefficient': 0.0, 'anchor': 8.0})
    if not isinstance(setting, dict) or set(setting) != {'coefficient', 'anchor'}:
        raise ValueError('lmr_depth_scaling requires exactly coefficient and anchor')
    for key, value in setting.items():
        try:
            valid = type(value) in (float, int) and math.isfinite(value)
        except OverflowError:
            valid = False
        if not valid:
            raise ValueError(f'lmr_depth_scaling {key} must be a finite number')
    if setting['coefficient'] < 0 or setting['anchor'] <= 0:
        raise ValueError('lmr_depth_scaling needs a nonnegative coefficient and positive anchor')
    return {key: float(value) for key, value in setting.items()}


def uci_options(profile):
    checking = checking_values(profile)
    return {**({'option.Rule50EvalDamping': str(profile['search']['rule50_eval_damping']).lower()}
               if 'rule50_eval_damping' in profile['search'] else {}),
            'option.QSFrontierChecks': str(checking['qs_frontier_checks']).lower(),
            'option.PartialRootResult': str(partial_root_result(profile)).lower()}


def parameters(profile):
    return {**({'rule50_eval_damping': profile['search']['rule50_eval_damping']}
               if 'rule50_eval_damping' in profile['search'] else {}), **{key: profile['search'][key] for key in
            ('lmr_scheme', 'futility_margins', 'reverse_futility_enabled')},
            **policy_values(profile), **checking_values(profile),
            'lmr_depth_scaling': lmr_depth_scaling(profile)}


def configurations(args, profiles, builds):
    output = args.output
    if args.preset == 'cloud-fixed-nodes' and any(p['search']['nmp_scheme'] != 'legacy' for p in profiles):
        raise ValueError('gated_dynamic NMP requires local-timed; selfplay has no per-player NMP selection')
    if args.preset == 'cloud-fixed-nodes' and len({piece_values(p) for p in profiles}) > 1:
        raise ValueError('different piece values require local-timed; selfplay has one compiled table')
    if args.preset == 'cloud-fixed-nodes' and any(partial_root_result(p) for p in profiles):
        raise ValueError('partial_root_result requires local-timed; selfplay uses completed iterations')
    if args.preset == 'local-timed' and any(lmr_depth_scaling(p)['coefficient'] > 0 for p in profiles):
        raise ValueError('lmr_depth_scaling requires cloud-fixed-nodes in this preparer; '
                         'direct UCI runs can set the engine startup arguments')
    sprt = dict(model='normalized', elo0=0, elo1=5 if args.preset == 'cloud-fixed-nodes' else 2,
                alpha=.05, beta=.05)
    names = ['candidate-' + profiles[0]['id'], 'control-' + profiles[1]['id']]
    if args.preset == 'cloud-fixed-nodes':
        config = {'schema': 'chilo.selfplay_match.v1',
                  'players': [{'name': name, 'parameters': parameters(p)} for name, p in zip(names, profiles)],
                  'weights': str(output / 'weights.bin'),
                  'openings': {'file': str(output / 'openings.fen'), 'order': 'random', 'seed': args.opening_seed},
                  'budget': {'mode': 'fixed_nodes_per_move', 'nodes': args.nodes}, 'max_pairs': args.pairs,
                  'sprt': sprt, 'adjudication': {'resign': {'movecount': 3, 'score': 600},
                      'draw': {'movenumber': 34, 'movecount': 8, 'score': 20}, 'maxmoves': 200}}
        command = [builds[0]['collector'], '--match-config', str(output / 'match.json'), '--run-dir', str(output / 'run')]
        commands = {'start': command, 'resume': command + ['--resume']}
    else:
        config = {'fastchess': str(output / 'fastchess'), 'concurrency': 2, 'rounds': args.pairs, 'games': 2,
                  'opening': {'file': str(output / 'openings.fen'), 'format': 'fen', 'order': 'random', 'seed': args.opening_seed},
                  'engine_a': {'options': uci_options(profiles[0])},
                  'engine_b': {'name': names[1], 'command': builds[1]['binary'], 'weights': str(output / 'weights.bin'),
                               'options': uci_options(profiles[1])},
                  'each': {'tc': args.tc, 'timemargin': 50, 'restart': 'on', 'proto': 'uci'},
                  'adjudication': {'resign': 'movecount=3 score=600', 'draw': 'movenumber=34 movecount=8 score=20', 'maxmoves': 200},
                  'sprt_profiles': {'normal': sprt}, 'autosave_interval': 20, 'rating_interval': 10,
                  'output': {'format': 'fastchess'}, 'report': {'penta': True},
                  'pgn': {'enabled': True, 'notation': 'san', 'nodes': True, 'nps': True, 'append': True},
                  'log': {'enabled': True, 'level': 'warn', 'engine': False, 'append': True}}
        command = [sys.executable, str(output / 'run_fastchess_sprt.py'), '--config', str(output / 'match.json'),
                   '--engine-a', builds[0]['binary'], '--name-a', names[0], '--net-a', str(output / 'weights.bin'),
                   '--run-dir', str(output / 'run'), '--sprt', 'normal']
        commands = {'start': command + ['--new'], 'resume': command + ['--resume']}
    return config, commands


def qualify(binary, weights, profile):
    scheme = profile['search']['lmr_scheme']
    partial_mode = str(partial_root_result(profile)).lower()
    script = 'uci\n' + ''.join(f'setoption name {key[7:]} value {value}\n'
                              for key, value in uci_options(profile).items())
    script += 'setoption name SearchTrace value true\nposition startpos\ngo depth 5\nquit\n'
    command = [binary, '--weights', str(weights), '--sync-search']
    scaling = lmr_depth_scaling(profile)
    if scaling['coefficient'] > 0:
        command += ['--lmr-depth-coefficient', str(scaling['coefficient']),
                    '--lmr-depth-anchor', str(scaling['anchor'])]
    result = subprocess.run(command, input=script, text=True, capture_output=True, check=True, timeout=60)
    match = re.search(r'depth_coefficient (\S+) depth_anchor (\S+)', result.stdout)
    scaling_ok = (tuple(map(float, match.groups())) == (scaling['coefficient'], scaling['anchor'])
                  if match else scaling['coefficient'] == 0)
    if (not scaling_ok or f'info string LMR {scheme}' not in result.stdout or
        nmp_diagnostic(profile) + '\n' not in result.stdout or
        checking_diagnostic(profile) + '\n' not in result.stdout or
        piece_values_diagnostic(profile) + '\n' not in result.stdout or
        'invalid ' in result.stdout or
        f"rule50_eval_damping {str(profile['search'].get('rule50_eval_damping', False)).lower()}" not in result.stdout or
        f"passed_pawn_policy {policy_values(profile)['lmr_passed_pawn_policy']}" not in result.stdout or
        f"pv_policy {policy_values(profile)['lmr_pv_policy']}" not in result.stdout or
        not any(f' partial_mode={partial_mode} ' in line
                for line in result.stdout.splitlines() if line.startswith('info string search_trace v=1 ')) or
        'bestmove ' not in result.stdout or not re.search(r'lmr_reductions [1-9][0-9]*', result.stdout) or
        not re.search(r'null_try [1-9][0-9]*', result.stdout)):
        raise ValueError(f'UCI qualification failed: {binary}')
    return result.stdout


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def prepare(args):
    if args.output.exists():
        raise ValueError('output directory already exists')
    if run(['git', 'status', '--porcelain', '--untracked-files=all'], cwd=REPO):
        raise ValueError('preparation requires a clean committed checkout')
    source = run(['git', 'rev-parse', 'HEAD'], cwd=REPO)
    weights_hash = sha256_file(args.weights)
    profiles = [load_profile(p, weights_hash, source) for p in (args.candidate, args.control)]
    entries = read_book(args.book, args.pairs)
    book_hash = sha256_file(args.book)
    compiler_path = shutil.which('g++')
    if not compiler_path:
        raise ValueError('g++ not found')
    compiler = {'path': str(Path(compiler_path).resolve()), 'version': run([compiler_path, '--version']),
                'sha256': sha256_file(Path(compiler_path))}
    cloud = args.preset == 'cloud-fixed-nodes'
    builds = [build_plan(p, source, compiler, args.output, cloud) for p in profiles]
    config, commands = configurations(args, profiles, builds)
    receipt = {'schema': 'chilo.search_preparation.v1', 'source_commit': source, 'source_dirty': False,
               'preset': args.preset, 'concurrency': 1 if cloud else 2, 'input_book_sha256': book_hash, 'weights_sha256': weights_hash, 'compiler': compiler, 'builds': builds, 'resolved_profiles': profiles,
               'profile_files': ['candidate.json', 'control.json'],
               'resolved_parameters': [dict(parameters(p), partial_root_result=partial_root_result(p)) for p in profiles],
               'resolved_nmp': [nmp_settings(p) for p in profiles],
               'resolved_piece_values': [piece_values(p) for p in profiles], 'opening_entries': entries,
               'configuration': config, 'commands': commands}
    if args.dry_run:
        print(json.dumps(receipt, indent=2))
        return
    args.output.mkdir(parents=True)
    # Failed preparations retain their logs and never acquire a runnable receipt.
    done = set()
    for build in builds:
        if build['key'] in done:
            continue
        done.add(build['key'])
        with (args.output / ('build-' + build['key'] + '.log')).open('w') as log:
            subprocess.run(build['command'], cwd=REPO, stdout=log, stderr=subprocess.STDOUT, check=True)
        destination = Path(build['binary'])
        destination.parent.mkdir(parents=True)
        shutil.copy2(build['target'], destination)
        verify_version(destination, 'profile-engine avx2')
        if cloud:
            shutil.copy2(Path(build['target']).with_name('selfplay_collect'), build['collector'])
    # Reject a source change during a build as well as at entry.
    if run(['git', 'rev-parse', 'HEAD'], cwd=REPO) != source or run(['git', 'status', '--porcelain'], cwd=REPO):
        raise ValueError('source changed during preparation')
    for name, path in [('candidate.json', args.candidate), ('control.json', args.control),
                       ('weights.bin', args.weights)]:
        shutil.copy2(path, args.output / name)
    # Freeze a plain FEN book shared by both runners (strip comments/blank lines).
    (args.output / 'openings.fen').write_text('\n'.join(line.strip() for line in args.book.read_text().splitlines()
                                             if line.strip() and not line.lstrip().startswith('#')) + '\n')
    if sha256_file(args.output / 'weights.bin') != weights_hash:
        raise ValueError('network changed during preparation')
    if [json.loads((args.output / name).read_text()) for name in ('candidate.json', 'control.json')] != profiles:
        raise ValueError('profile changed during preparation')
    if sha256_file(args.book) != book_hash:
        raise ValueError('opening book changed during preparation')
    read_book(args.output / 'openings.fen', args.pairs)
    for index, (profile, build) in enumerate(zip(profiles, builds)):
        (args.output / f'qualification-{index}.txt').write_text(
            qualify(build['binary'], args.output / 'weights.bin', profile))
    write_json(args.output / 'match.json', config)
    shutil.copy2(REPO / 'scripts' / 'launch_search_match.py', args.output / 'launch.py')
    if not cloud:
        shutil.copy2(args.fastchess, args.output / 'fastchess')
        shutil.copy2(REPO / 'scripts' / 'run_fastchess_sprt.py', args.output / 'run_fastchess_sprt.py')
        # Wrapper dry-run parses the complete command without starting fastchess.
        result = run(commands['start'] + ['--dry-run'])
        (args.output / 'fastchess-command.txt').write_text(result + '\n')
    else:
        result = run(commands['start'] + ['--validate-only'])
        (args.output / 'selfplay-validation.json').write_text(result + '\n')
    (args.output / 'COMMANDS.txt').write_text('\n'.join(
        f'{mode}: {shlex.join([sys.executable, str(args.output / "launch.py"), mode])}'
        for mode in ('verify', 'dry-run', 'start', 'resume')) + '\n')
    receipt['frozen_files'] = {str(p.relative_to(args.output)): sha256_file(p)
                              for p in sorted(args.output.rglob('*')) if p.is_file()}
    write_json(args.output / 'preparation.json', receipt)
    print(f'Prepared; no match started. Commands: {args.output / "COMMANDS.txt"}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('candidate', 'control', 'weights', 'book', 'output'):
        parser.add_argument('--' + name, type=lambda v: Path(v).expanduser().resolve(), required=True)
    parser.add_argument('--preset', choices=['cloud-fixed-nodes', 'local-timed'], required=True)
    parser.add_argument('--opening-seed', type=int, required=True)
    parser.add_argument('--nodes', type=int, default=None)
    parser.add_argument('--pairs', type=int)
    parser.add_argument('--tc')
    parser.add_argument('--fastchess', type=lambda v: Path(v).expanduser().resolve(), default=Path('/usr/local/bin/fastchess'))
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    if not 0 <= args.opening_seed <= 4294967295:
        parser.error('opening seed must be between 0 and 4294967295')
    if args.preset == 'local-timed':
        if not args.tc or args.pairs is None:
            parser.error('local-timed requires --tc and --pairs')
        if not re.fullmatch(r'(?:[1-9][0-9]*/)?(?:[0-9]+(?::[0-5][0-9])?(?:\.[0-9]+)?)(?:\+[0-9]+(?:\.[0-9]+)?)?', args.tc):
            parser.error('invalid time control')
        if args.nodes is not None:
            parser.error('--nodes applies only to cloud-fixed-nodes')
        if not args.fastchess.is_file() or not os.access(args.fastchess, os.X_OK):
            parser.error('fastchess must be an executable file')
    else:
        if args.tc:
            parser.error('--tc applies only to local-timed')
        args.pairs = args.pairs if args.pairs is not None else 15000
        args.nodes = args.nodes if args.nodes is not None else 120000
    if not 1 <= args.pairs <= 2147483647 or (args.nodes is not None and not 1 <= args.nodes <= 9223372036854775807):
        parser.error('invalid node budget or pair cap')
    try:
        prepare(args)
        return 0
    except (ValueError, KeyError, TypeError, OSError, VariantBuildError, subprocess.SubprocessError) as exc:
        parser.exit(1, f'fatal: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
