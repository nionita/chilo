"""Contract and process tests for executable search profiles; no matches."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_search_match as prep
import launch_search_match as launch
import run_fastchess_sprt as wrapper

ROOT = prep.REPO


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.profile = json.loads((ROOT / 'experiments/profiles/search-01-logquiet.json').read_text())
        self.profile['search']['check_extension_policy'] = 'nonnegative_see'
        self.profile['search']['lmr_pv_policy'] = 'subtract_one_before_clip'
        self.path = self.root / 'profile.json'

    def load(self):
        self.path.write_text(json.dumps(self.profile))
        with mock.patch.object(prep.subprocess, 'run'), mock.patch.object(prep, 'run', return_value='abc'):
            return prep.load_profile(self.path, self.profile['network']['sha256'], 'abc')

    def test_rule50_damping(self):
        self.assertNotIn('rule50_eval_damping', prep.parameters(self.load()))
        for enabled in (False, True):
            self.profile['search']['rule50_eval_damping'] = enabled
            p = self.load()
            self.assertEqual(prep.parameters(p)['rule50_eval_damping'], enabled)
            self.assertEqual(prep.uci_options(p)['option.Rule50EvalDamping'], str(enabled).lower())
        for invalid in (1, 'true', None):
            self.profile['search']['rule50_eval_damping'] = invalid
            with self.assertRaises(ValueError):
                self.load()

    def test_qs_policy(self):
        self.assertEqual(prep.parameters(self.load())['qs_promotion_policy'], 'all')
        self.profile['search']['qs_promotion_policy'] = 'all'
        self.assertNotIn('option.QSPromotions', prep.uci_options(self.load()))
        for retired in ('queen_only', 'invalid'):
            self.profile['search']['qs_promotion_policy'] = retired
            with self.assertRaisesRegex(ValueError, 'QS promotion policy'):
                self.load()

    def test_lmr_depth_scaling_in_both_presets(self):
        control = self.load()
        self.assertEqual(prep.parameters(control)['lmr_depth_scaling'], {'coefficient': 0.0, 'anchor': 8.0})
        setting = {'coefficient': 0.40, 'anchor': 5}
        for invalid in (None, {}, {'coefficient': True, 'anchor': 5},
                        {'coefficient': 0.40, 'anchor': float('nan')},
                        {'coefficient': 0.40, 'anchor': 0}):
            self.profile['search']['lmr_depth_scaling'] = invalid
            with self.assertRaisesRegex(ValueError, 'lmr_depth_scaling'):
                self.load()

        self.profile['search']['lmr_depth_scaling'] = setting
        candidate = self.load()
        args = self.args()
        builds = [prep.build_plan(p, 'abc', {'path': '/usr/bin/g++'}, args.output, True)
                  for p in (candidate, control)]
        cfg, _ = prep.configurations(args, [candidate, control], builds)
        self.assertEqual(builds[0]['collector'], builds[1]['collector'])
        self.assertEqual(cfg['players'][0]['parameters']['lmr_depth_scaling'], setting)
        args.preset = 'local-timed'
        builds = [prep.build_plan(p, 'abc', {'path': '/usr/bin/g++'}, args.output, False)
                  for p in (candidate, control)]
        cfg, commands = prep.configurations(args, [candidate, control], builds)
        self.assertIn(builds[0]['binary'], commands['start'])
        self.assertEqual(cfg['engine_b']['command'], builds[1]['binary'])
        self.assertNotEqual(builds[0]['key'], builds[1]['key'])
        self.assertIn('-DCHILO_LMR_DEPTH_COEFFICIENT=0.4', ' '.join(builds[0]['command']))
        self.assertIn('-DCHILO_LMR_DEPTH_ANCHOR=5.0', ' '.join(builds[0]['command']))
        self.assertIn('-DCHILO_LMR_DEPTH_COEFFICIENT=0.0', ' '.join(builds[1]['command']))

    def test_current_profiles_and_margin_indexing(self):
        p = self.load()
        build = prep.build_plan(p, 'abc', {'path': '/usr/bin/g++'}, self.root, True)
        self.assertIn('-DCHILO_FUTILITY_MARGINS=0,0,40,158,488,754,0,0', ' '.join(build['command']))
        self.assertEqual(len(build['command'][-2:]), 2)

    def test_unsupported_settings_and_margins(self):
        for field, value in [('lmr_scheme', 'legacy'), ('lmr_scheme', 'other'), ('nmp_scheme', 'dynamic'),
                             ('reverse_futility_enabled', True), ('futility_margins', [False]),
                             ('futility_margins', [0, -1]), ('futility_margins', [2, 1]),
                             ('futility_margins_indexing', 'depth_0_first'), ('extra', 1)]:
            original = dict(self.profile['search'])
            self.profile['search'][field] = value
            with self.subTest(field=field, value=value), self.assertRaises((ValueError, prep.VariantBuildError)):
                self.load()
            self.profile['search'] = original
        self.profile['required_compile_defines']['EXTRA'] = 1
        with self.assertRaises(ValueError):
            self.load()

    def gated(self, offset=-51, multiplier=5, base=4):
        self.profile['search'].update(nmp_scheme='gated_dynamic', nmp_parameters={
            'eval_offset': offset, 'eval_depth_multiplier': multiplier, 'reduction_base': base})
        self.profile['required_compile_defines'] = {'CHILO_NMP_GATED_DYNAMIC': 1}
        return self.load()

    def test_piece_values_preserve_old_profiles_and_select_adopted_table(self):
        old = self.load()
        self.assertEqual(prep.piece_values(old), (100, 330, 330, 500, 900))
        self.profile['search']['piece_values'] = [185, 760, 760, 1010, 1497]
        new = self.load()
        builds = [prep.build_plan(p, 'abc', {'path': '/usr/bin/g++'}, self.root, False)
                  for p in (new, old)]
        self.assertIn('-DCHILO_PIECE_VALUE_PROFILE=2', ' '.join(builds[0]['command']))
        self.assertIn('-DCHILO_PIECE_VALUE_PROFILE=0', ' '.join(builds[1]['command']))
        self.assertNotEqual(builds[0]['key'], builds[1]['key'])
        with self.assertRaisesRegex(ValueError, 'one compiled table'):
            prep.configurations(self.args('cloud-fixed-nodes'), [new, old], builds)
        self.profile['search']['piece_values'] = [185, 760, 760, 1010, 1498]
        with self.assertRaisesRegex(ValueError, 'piece_values'):
            self.load()

    def test_nmp_tuples_compile_separately(self):
        keys = []
        for offset, multiplier in ((-100, 21), (-51, 5)):
            p = self.gated(offset, multiplier)
            build = prep.build_plan(p, 'abc', {'path': '/usr/bin/g++'}, self.root, False)
            flags = ' '.join(build['command'])
            for key, value in {'EVAL_OFFSET': offset, 'EVAL_DEPTH_MULTIPLIER': multiplier,
                               'REDUCTION_BASE': 4, 'MIN_BETA': -2000,
                               'REDUCTION_DEPTH_DIVISOR': 4, 'REDUCTION_EVAL_DIVISOR': 512,
                               'GATED_DYNAMIC': 1}.items():
                self.assertIn(f'-DCHILO_NMP_{key}={value}', flags)
            keys.append(build['key'])
        self.assertNotEqual(*keys)
        legacy = json.loads((ROOT / 'experiments/profiles/search-01-logquiet.json').read_text())
        self.assertNotIn(prep.build_plan(legacy, 'abc', {'path': '/usr/bin/g++'}, self.root, False)['key'], keys)

    def test_nmp_parameter_validation_and_fixed_shape(self):
        self.gated()
        original = dict(self.profile['search']['nmp_parameters'])
        for field, value in [('eval_offset', True), ('eval_offset', -1000001),
                             ('eval_depth_multiplier', -1), ('eval_depth_multiplier', 1.5),
                             ('reduction_base', 0), ('reduction_base', 65),
                             ('reduction_depth_divisor', 5), ('min_beta', -1000)]:
            self.profile['search']['nmp_parameters'] = {**original, field: value}
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.load()
        self.profile['search']['nmp_parameters'] = original
        for field in original:
            self.profile['search']['nmp_parameters'] = {k: v for k, v in original.items() if k != field}
            with self.subTest(missing=field), self.assertRaises(ValueError):
                self.load()
        self.profile['search']['nmp_parameters'] = original
        self.profile['required_compile_defines']['CHILO_NMP_GATED_DYNAMIC'] = 0
        with self.assertRaisesRegex(ValueError, 'compile overrides'):
            self.load()
        self.profile['required_compile_defines']['CHILO_NMP_GATED_DYNAMIC'] = True
        with self.assertRaisesRegex(ValueError, 'compile overrides'):
            self.load()
        self.profile['search']['nmp_scheme'] = 'legacy'
        with self.assertRaisesRegex(ValueError, 'legacy NMP'):
            self.load()

    def test_nmp_timed_configuration_and_cloud_rejection(self):
        legacy = self.load()
        p = self.gated()
        args = self.args('local-timed')
        profiles = [p, legacy]
        builds = [prep.build_plan(v, 'abc', {'path': '/usr/bin/g++'}, self.root, False) for v in profiles]
        cfg, commands = prep.configurations(args, profiles, builds)
        self.assertIn(builds[0]['binary'], commands['start'])
        self.assertEqual(cfg['engine_b']['command'], builds[1]['binary'])
        self.assertNotEqual(builds[0]['binary'], builds[1]['binary'])
        self.assertEqual(cfg['engine_a']['options'], cfg['engine_b']['options'])
        args.preset = 'cloud-fixed-nodes'
        with self.assertRaisesRegex(ValueError, 'no per-player NMP'):
            prep.configurations(args, profiles, builds)
        with self.assertRaisesRegex(ValueError, 'local-timed'):
            prep.build_plan(p, 'abc', {'path': '/usr/bin/g++'}, self.root, True)

    def test_nmp_qualification_refuses_wrong_compiled_settings_and_inactive_search(self):
        p = self.gated()
        diagnostic = prep.nmp_diagnostic(p)
        p['search']['nmp_parameters'] = dict(reversed(list(p['search']['nmp_parameters'].items())))
        self.assertEqual(prep.nmp_diagnostic(p), diagnostic)
        stdout = ('info string LMR log_quiet passed_pawn_policy exclude_all '
                  'pv_policy subtract_one_before_clip rule50_eval_damping false\nlmr_reductions 5 null_try 4\n'
                  'info string search_trace v=1 partial_mode=false selected_move=e2e4\nbestmove e2e4\n'
                  + diagnostic + '\n' + prep.checking_diagnostic(p) + '\n'
                  + prep.piece_values_diagnostic(p) + '\n')
        for valid, output in [(True, stdout), (False, stdout.replace('eval_offset -51', 'eval_offset -100')),
                              (False, stdout.replace('null_try 4', 'null_try 0')),
                              (False, stdout.replace('partial_mode=false', 'partial_mode=true')),
                              (False, stdout.replace(diagnostic, 'info string NMP legacy'))]:
            with self.subTest(valid=valid, output=output), mock.patch.object(prep.subprocess, 'run',
                    return_value=argparse.Namespace(stdout=output)):
                if valid:
                    self.assertEqual(prep.qualify('engine', 'net', p), output)
                else:
                    with self.assertRaisesRegex(ValueError, 'qualification failed'):
                        prep.qualify('engine', 'net', p)

    def test_pv_before_in_cloud_config_and_absent_from_timed_options(self):
        profile = self.load()
        for preset in ('cloud-fixed-nodes', 'local-timed'):
            args = self.args(preset)
            builds = [prep.build_plan(profile, 'abc', {'path': '/usr/bin/g++'}, args.output,
                                      preset == 'cloud-fixed-nodes')] * 2
            config, _ = prep.configurations(args, [profile, profile], builds)
            if preset == 'cloud-fixed-nodes':
                for player in config['players']:
                    self.assertEqual(player['parameters']['lmr_pv_policy'], 'subtract_one_before_clip')
                    self.assertEqual(player['parameters']['lmr_passed_pawn_policy'], 'exclude_all')
            else:
                for side in ('engine_a', 'engine_b'):
                    self.assertEqual(config[side]['options'], {
                        'option.QSFrontierChecks': 'false', 'option.PartialRootResult': 'false'})

    def test_retired_lmr_profile_settings(self):
        for value in ('exclude', 'subtract_one_after_clip', 'bad', None):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'lmr_pv_policy'):
                self.profile['search']['lmr_pv_policy'] = value
                self.load()
        del self.profile['search']['lmr_pv_policy']
        with self.assertRaisesRegex(ValueError, 'lmr_pv_policy'):
            self.load()
        self.profile['search']['lmr_pv_policy'] = 'subtract_one_before_clip'
        self.profile['search']['lmr_passed_pawn_policy'] = 'exclude_rank_6_7'
        with self.assertRaisesRegex(ValueError, 'passed-pawn policy'):
            self.load()

    def test_partial_root_profile_selection(self):
        historical = self.load()
        self.profile['search']['partial_root_result'] = True
        adopted = self.load()
        profiles = [adopted, historical]
        args = self.args('local-timed')
        builds = [prep.build_plan(p, 'abc', {'path': '/usr/bin/g++'}, self.root, False) for p in profiles]
        config, _ = prep.configurations(args, profiles, builds)
        self.assertEqual(config['engine_a']['options']['option.PartialRootResult'], 'true')
        self.assertEqual(config['engine_b']['options']['option.PartialRootResult'], 'false')
        args.preset = 'cloud-fixed-nodes'
        config, _ = prep.configurations(args, profiles, builds)
        self.assertIs(config['players'][0]['parameters']['partial_root_result'], True)
        self.assertNotIn('partial_root_result', config['players'][1]['parameters'])
        self.profile['search']['partial_root_result'] = 'true'
        with self.assertRaisesRegex(ValueError, 'partial_root_result must be boolean'):
            self.load()

    def test_fixed_extension_policy_and_frontier_option(self):
        self.assertEqual(prep.checking_values(self.load()),
                         {'qs_frontier_checks': False, 'check_extension_policy': 'nonnegative_see'})
        self.profile['search']['qs_frontier_checks'] = True
        profile = self.load()
        self.assertTrue(prep.parameters(profile)['qs_frontier_checks'])
        self.assertEqual(prep.parameters(profile)['check_extension_policy'], 'nonnegative_see')
        self.assertEqual(prep.uci_options(profile)['option.QSFrontierChecks'], 'true')
        self.assertNotIn('option.CheckExtensions', prep.uci_options(profile))

        for legacy in ('search-01-logquiet', 'search-03-checking'):
            self.profile = json.loads((ROOT / 'experiments/profiles' / (legacy + '.json')).read_text())
            with self.assertRaisesRegex(ValueError, 'historical profiles'):
                self.load()

    def test_wrong_network_and_minimum_commit(self):
        self.path.write_text(json.dumps(self.profile))
        with self.assertRaisesRegex(ValueError, 'network hash'):
            prep.load_profile(self.path, 'wrong', 'abc')
        with mock.patch.object(prep.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, 'git')):
            with self.assertRaises(subprocess.CalledProcessError):
                prep.load_profile(self.path, self.profile['network']['sha256'], 'abc')

    def args(self, preset='cloud-fixed-nodes'):
        book = self.root / 'book.fen'
        book.write_text('# book\nrnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1\n')
        net = self.root / 'weights.bin'
        net.write_bytes(b'net')
        return argparse.Namespace(output=self.root / 'prepared', candidate=self.path, control=self.path,
                                  weights=net, book=book, pairs=1, nodes=120000, opening_seed=123,
                                  preset=preset, tc='10+0.1', fastchess=Path('/usr/local/bin/fastchess'), dry_run=True)

    def test_caps_and_configurations(self):
        for preset in ('cloud-fixed-nodes', 'local-timed'):
            args = self.args(preset)
            p = self.profile
            builds = [prep.build_plan(p, 'abc', {'path': '/usr/bin/g++'}, args.output, True)] * 2
            cfg, commands = prep.configurations(args, [p, p], builds)
            self.assertIn('resume', commands)
            if preset == 'cloud-fixed-nodes':
                self.assertEqual(cfg['sprt']['elo1'], 5)
                self.assertEqual(cfg['players'][0]['parameters']['lmr_scheme'], 'log_quiet')
                self.assertEqual(cfg['max_pairs'], 1)
            else:
                self.assertEqual(cfg['concurrency'], 2)
                self.assertEqual(cfg['sprt_profiles']['normal']['elo1'], 2)
                self.assertEqual(cfg['each']['tc'], '10+0.1')
                self.assertNotIn('option.LMR', cfg['engine_a']['options'])
                self.assertEqual(cfg['opening']['seed'], 123)

    def test_insufficient_and_duplicate_openings(self):
        args = self.args()
        with self.assertRaisesRegex(ValueError, 'insufficient'):
            prep.read_book(args.book, 2)
        args.book.write_text(args.book.read_text() * 2)
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            prep.read_book(args.book, 1)

    def test_dirty_source_existing_output_and_dry_run(self):
        args = self.args()
        with mock.patch.object(prep, 'run', return_value='dirty'):
            with self.assertRaisesRegex(ValueError, 'clean committed'):
                prep.prepare(args)
        with mock.patch.object(prep, 'run', side_effect=['', 'abc', 'compiler']), \
             mock.patch.object(prep, 'load_profile', return_value=self.profile), \
             mock.patch.object(prep.subprocess, 'run') as build, contextlib.redirect_stdout(io.StringIO()):
            prep.prepare(args)
            build.assert_not_called()
        self.assertFalse(args.output.exists())
        args.output.mkdir()
        with self.assertRaisesRegex(ValueError, 'already exists'):
            prep.prepare(args)

    def test_failed_build_never_creates_launchable_receipt(self):
        args = self.args()
        args.dry_run = False
        with mock.patch.object(prep, 'run', side_effect=['', 'abc', 'compiler']), \
             mock.patch.object(prep, 'load_profile', return_value=self.profile), \
             mock.patch.object(prep.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, 'make')):
            with self.assertRaises(subprocess.CalledProcessError):
                prep.prepare(args)
        self.assertFalse((args.output / 'preparation.json').exists())

    def test_frozen_inputs(self):
        for name in ('match.json', 'candidate.json', 'control.json', 'weights.bin', 'openings.fen', 'engine', 'runner.py'):
            (self.root / name).write_text('original')
        receipt = {'frozen_files': {p.name: launch.sha256(p) for p in self.root.iterdir()}}
        (self.root / 'preparation.json').write_text(json.dumps(receipt))
        self.assertEqual(launch.verify(self.root), receipt)
        for name in receipt['frozen_files']:
            path = self.root / name
            path.write_text('changed')
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'frozen input'):
                launch.verify(self.root)
            path.write_text('original')

    def test_wrapper_a_options_seed_and_resume_metadata(self):
        config = {'engine_a': {'options': {'option.LMR': 'log_quiet'}},
                  'engine_b': {'command': '/tmp/control', 'options': {'option.LMR': 'legacy'}}}
        args = wrapper.parse_args(['--engine-a', '/tmp/candidate'])
        specs = wrapper.effective_engine_specs(config, self.root / 'match.json', args)
        self.assertIn('option.LMR=log_quiet', wrapper.engine_options(specs['a']))
        self.assertEqual(wrapper.serialize_engine_spec(specs['a'])['options'], {'option.LMR': 'log_quiet'})
        argv = []
        wrapper.append_opening_args(argv, {'file': 'book.epd', 'format': 'epd', 'seed': 123}, self.root)
        self.assertEqual(argv[:2], ['-srand', '123'])
        self.assertFalse(any('seed=' in s for s in argv))
        with self.assertRaises(SystemExit):
            wrapper.append_opening_args([], {'file': 'book', 'format': 'fen', 'seed': -1}, self.root)


class UciTests(unittest.TestCase):
    def test_sync_hash_and_retired_lmr_option(self):
        binary = Path(os.environ.get('CHILO_UCI_TEST_BINARY', ROOT / 'build/release-avx2/chilo'))
        if not binary.exists():
            self.skipTest('build AVX2 chilo first')
        text = ('uci\nsetoption name Hash value 64\n'
                'setoption name LMRPVPolicy value subtract_one_after_clip\n'
                'go depth 5\nucinewgame\nposition startpos\n'
                'setoption name Hash value 0\nsetoption name Hash value 1025\n'
                'setoption name Hash value 64MB\nsetoption name LMRPVPolicy value invalid\n'
                'go depth 5\nquit\n')
        result = subprocess.run([str(binary), '--sync-search'], input=text, text=True,
                                capture_output=True, timeout=60, check=True)
        options = [line.split()[2] for line in result.stdout.splitlines() if line.startswith('option name ')]
        self.assertCountEqual(options, ['Hash', 'Rule50EvalDamping', 'QSFrontierChecks',
                                        'PartialRootResult', 'SearchTrace', 'SyzygyPath', 'SyzygyProbeLimit'])
        self.assertIn('option name Hash type spin default 24 min 1 max 1024', result.stdout)
        self.assertEqual(result.stdout.count('pv_policy subtract_one_before_clip'), 2)
        self.assertEqual(result.stdout.count('invalid Hash value'), 3)
        self.assertEqual(result.stdout.count('invalid LMRPVPolicy option is retired'), 2)
        self.assertEqual(result.stdout.count('bestmove '), 2)
        self.assertRegex(result.stdout, r'lmr_reductions [1-9][0-9]*')

    def test_lmr_depth_scaling_adopted_default(self):
        binary = Path(os.environ.get('CHILO_UCI_TEST_BINARY', ROOT / 'build/release-avx2/chilo'))
        if not binary.exists():
            self.skipTest('build AVX2 chilo first')
        fen = 'r1bq1rk1/pp2ppbp/2n2np1/3P4/3N4/2N1BP2/PPPQ2PP/2KR1B1R b - - 0 1'
        script = f'position fen {fen}\ngo nodes 120000\nquit\n'

        def search(*args):
            return subprocess.run([str(binary), '--sync-search', *args], input=script, text=True,
                                  capture_output=True, timeout=60, check=True).stdout

        default = search()
        explicit = search('--lmr-depth-coefficient', '0.40', '--lmr-depth-anchor', '5')
        disabled = search('--lmr-depth-coefficient', '0')
        for output in (default, explicit):
            settings = next(line for line in output.splitlines() if line.startswith('info string LMR '))
            self.assertIn('pv_policy subtract_one_before_clip', settings)
            coefficient, anchor = settings.split()[-3::2]
            self.assertEqual((float(coefficient), float(anchor)), (0.40, 5.0))
            self.assertRegex(output, r'lmr_depth_scaled_scouts [1-9][0-9]*')
        self.assertNotRegex(disabled, r'lmr_depth_scaled_scouts [1-9][0-9]*')
        prefixes = ('info string LMR ', 'bestmove ')
        self.assertEqual([line for line in default.splitlines() if line.startswith(prefixes)],
                         [line for line in explicit.splitlines() if line.startswith(prefixes)])

    def test_partial_root_adopted_default_and_trace(self):
        binary = Path(os.environ.get('CHILO_UCI_TEST_BINARY', ROOT / 'build/release-avx2/chilo'))
        if not binary.exists():
            self.skipTest('build AVX2 chilo first')
        fen = 'rnbqkbnr/pp1ppppp/8/2p5/4P3/8/PPPP1PPP/RNBQKBNR w KQkq c6 0 2'
        def search(options):
            text = 'uci\n' + options + f'position fen {fen}\ngo nodes 435\nquit\n'
            return subprocess.run([str(binary), '--sync-search'], input=text, text=True,
                                  capture_output=True, timeout=10, check=True).stdout
        default = search('')
        self.assertIn('option name PartialRootResult type check default true\n', default)
        self.assertIn('option name SearchTrace type check default false\n', default)
        self.assertNotIn('info string search_trace ', default)
        traced = search('setoption name SearchTrace value true\n')
        control = search('setoption name SearchTrace value true\nsetoption name PartialRootResult value false\n')
        for output, partial, move_field in ((traced, 'true', 'partial_move'),
                                             (control, 'false', 'completed_move')):
            line = next(line for line in output.splitlines() if line.startswith('info string search_trace '))
            fields = dict(token.split('=', 1) for token in line.split()[3:])
            self.assertEqual(fields['partial_mode'], partial)
            self.assertEqual(fields['selected_partial'], partial)
            self.assertNotEqual(fields['partial_move'], fields['completed_move'])
            self.assertEqual(fields['selected_move'], fields[move_field])
            self.assertIn(f"bestmove {fields[move_field]}\n", output)
            if partial == 'true':
                self.assertIn(f"bestmove {fields[move_field]}\n", default)

    def test_check_extension_policy_and_frontier_uci_toggle(self):
        binary = Path(os.environ.get('CHILO_UCI_TEST_BINARY', ROOT / 'build/release-avx2/chilo'))
        if not binary.exists():
            self.skipTest('build AVX2 chilo first')
        position = 'position fen 7k/8/8/8/8/8/8/R3K3 w - - 0 1\n'
        commands = ('uci\n' + position + 'go depth 1\n'
                    'setoption name CheckExtensionSEE value false\n'
                    'setoption name CheckExtensions value false\n'
                    'setoption name QSFrontierChecks value false\n' + position + 'go depth 1\nquit\n')
        output = subprocess.run([str(binary), '--sync-search'], input=commands, text=True,
                                capture_output=True, timeout=10, check=True).stdout
        self.assertIn('option name QSFrontierChecks type check default true', output)
        self.assertIn('invalid CheckExtensions option is retired', output)
        self.assertIn('invalid CheckExtensionSEE option is retired', output)
        self.assertEqual([line for line in output.splitlines() if line.startswith('info string checking ')],
                         ['info string checking qs_frontier_checks true check_extension_policy nonnegative_see',
                          'info string checking qs_frontier_checks false check_extension_policy nonnegative_see'])
        depths = [line for line in output.splitlines() if line.startswith('info depth 1 ')]
        self.assertEqual(len(depths), 2)
        for line in depths:
            self.assertRegex(line, r'check_extensions [1-9][0-9]* ')
        retired = subprocess.run([str(binary), '--no-check-extensions'], text=True,
                                 capture_output=True, timeout=10)
        self.assertNotEqual(retired.returncode, 0)
        self.assertIn('is retired', retired.stderr)

    def test_pv_before_on_targeted_position(self):
        from fixed_depth_common import search
        binary = Path(os.environ.get('CHILO_UCI_TEST_BINARY', ROOT / 'build/release-avx2/chilo'))
        if not binary.exists():
            self.skipTest('build AVX2 chilo first')
        result = search([binary], 'position fen r3k2r/8/8/8/1P1P1P2/8/8/RNBQKBNR w KQkq - 0 1',
                        6, {}, timeout=10)
        self.assertGreater(result['lmr_pv_reductions'], 0)
        self.assertEqual(result['lmr_passed_pawn_reductions'], 0)
        self.assertLessEqual(result['lmr_pv_researches'], result['lmr_pv_reductions'])

    def test_async_immediate_resize_stops_and_joins(self):
        binary = Path(os.environ.get('CHILO_UCI_TEST_BINARY', ROOT / 'build/release-avx2/chilo'))
        if not binary.exists():
            self.skipTest('build AVX2 chilo first')
        text = ('position startpos moves g1f3 g8f6 f3g1 f6g8\n'
                'go depth 60\nsetoption name Hash value 64\n'
                'go depth 60\nsetoption name Hash value 24\nisready\nquit\n')
        result = subprocess.run([str(binary), '--async-search'], input=text, text=True,
                                capture_output=True, timeout=10, check=True)
        self.assertIn('readyok', result.stdout)
        self.assertNotIn('invalid Hash', result.stdout)
        self.assertEqual(result.stdout.count('bestmove '), 2)


if __name__ == '__main__':
    unittest.main()
