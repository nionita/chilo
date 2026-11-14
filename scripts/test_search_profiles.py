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
        self.path = self.root / 'profile.json'

    def load(self):
        self.path.write_text(json.dumps(self.profile))
        with mock.patch.object(prep.subprocess, 'run'), mock.patch.object(prep, 'run', return_value='abc'):
            return prep.load_profile(self.path, self.profile['network']['sha256'], 'abc')

    def test_current_profiles_and_margin_indexing(self):
        for scheme in ('legacy', 'log_quiet'):
            self.profile['search']['lmr_scheme'] = scheme
            p = self.load()
            build = prep.build_plan(p, 'abc', {'path': '/usr/bin/g++'}, self.root, True)
            self.assertIn('-DCHILO_FUTILITY_MARGINS=0,0,40,158,488,754,0,0', ' '.join(build['command']))
            self.assertEqual(len(build['command'][-2:]), 2)

    def test_unsupported_settings_and_margins(self):
        for field, value in [('lmr_scheme', 'other'), ('nmp_scheme', 'dynamic'),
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

    def test_policy_combinations_propagate_to_both_presets(self):
        for pawn in ('exclude_all', 'exclude_rank_6_7'):
            for pv in ('exclude', 'subtract_one_before_clip', 'subtract_one_after_clip'):
                self.profile['search'].update(lmr_passed_pawn_policy=pawn, lmr_pv_policy=pv)
                profile = self.load()
                for preset in ('cloud-fixed-nodes', 'local-timed'):
                    args = self.args(preset)
                    builds = [prep.build_plan(profile, 'abc', {'path':'/usr/bin/g++'}, args.output, True)] * 2
                    config, commands = prep.configurations(args, [profile,profile], builds)
                    if preset == 'cloud-fixed-nodes':
                        self.assertEqual(config['players'][0]['parameters']['lmr_pv_policy'], pv)
                        self.assertEqual(config['players'][0]['parameters']['lmr_passed_pawn_policy'], pawn)
                    else:
                        for side in ('engine_a','engine_b'):
                            self.assertEqual(config[side]['options']['option.LMRPVPolicy'], pv)
                            self.assertEqual(config[side]['options']['option.LMRPassedPawnPolicy'], pawn)
        self.profile['search']['lmr_pv_policy'] = 'bad'
        with self.assertRaisesRegex(ValueError, 'LMR policy'):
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
                self.assertEqual(cfg['engine_a']['options']['option.LMR'], 'log_quiet')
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
    def test_sync_selections_persist_and_invalid(self):
        binary = Path(os.environ.get('CHILO_UCI_TEST_BINARY', ROOT / 'build/release-avx2/chilo'))
        if not binary.exists():
            self.skipTest('build AVX2 chilo first')
        text = 'uci\nsetoption name LMR value log_quiet\ngo depth 5\nucinewgame\nposition startpos\ngo depth 5\nsetoption name LMR value bad\ngo depth 5\nsetoption name LMR value legacy\ngo depth 5\nquit\n'
        result = subprocess.run([str(binary), '--sync-search'], input=text, text=True, capture_output=True, timeout=60, check=True)
        self.assertIn('option name LMR type combo default legacy var legacy var log_quiet', result.stdout)
        self.assertEqual(result.stdout.count('info string LMR log_quiet'), 3)
        self.assertEqual(result.stdout.count('info string LMR legacy'), 1)
        self.assertIn('invalid LMR value', result.stdout)
        self.assertEqual(result.stdout.count('bestmove '), 4)
        self.assertRegex(result.stdout, r'lmr_reductions [1-9][0-9]*')

    def test_policy_options_persistence_invalid_and_async_switching(self):
        binary = Path(os.environ.get('CHILO_UCI_TEST_BINARY', ROOT / 'build/release-avx2/chilo'))
        if not binary.exists():
            self.skipTest('build AVX2 chilo first')
        for mode in ('--sync-search', '--async-search'):
            depth = 5 if mode == '--sync-search' else 60
            text = ('uci\nsetoption name LMR value log_quiet\n'
                    'setoption name LMRPVPolicy value subtract_one_after_clip\n'
                    f'go depth {depth}\n'
                    'setoption name LMRPassedPawnPolicy value exclude_rank_6_7\n'
                    'ucinewgame\nposition startpos\n'
                    'setoption name LMRPVPolicy value invalid\n'
                    f'go depth {depth}\nquit\n')
            result = subprocess.run([str(binary), mode], input=text, text=True, capture_output=True, timeout=10, check=True)
            self.assertIn('option name LMRPassedPawnPolicy type combo', result.stdout)
            self.assertIn('option name LMRPVPolicy type combo', result.stdout)
            self.assertEqual(result.stdout.count('pv_policy subtract_one_after_clip'), 2)
            self.assertIn('passed_pawn_policy exclude_rank_6_7', result.stdout)
            self.assertIn('invalid LMRPVPolicy', result.stdout)
            self.assertEqual(result.stdout.count('bestmove '), 2)

    def test_all_policy_combinations_search_on_targeted_position(self):
        from fixed_depth_common import search
        binary = Path(os.environ.get('CHILO_UCI_TEST_BINARY', ROOT / 'build/release-avx2/chilo'))
        if not binary.exists():
            self.skipTest('build AVX2 chilo first')
        for pawn in ('exclude_all', 'exclude_rank_6_7'):
            for pv in ('exclude', 'subtract_one_before_clip', 'subtract_one_after_clip'):
                result = search([binary], 'position fen r3k2r/8/8/8/1P1P1P2/8/8/RNBQKBNR w KQkq - 0 1', 6,
                                {'LMR':'log_quiet','LMRPassedPawnPolicy':pawn,'LMRPVPolicy':pv}, timeout=10)
                self.assertEqual(result['lmr_pv_reductions'] > 0, pv != 'exclude')
                self.assertEqual(result['lmr_passed_pawn_reductions'] > 0, pawn != 'exclude_all')
                self.assertLessEqual(result['lmr_pv_researches'], result['lmr_pv_reductions'])
                self.assertLessEqual(result['lmr_passed_pawn_researches'], result['lmr_passed_pawn_reductions'])

    def test_async_immediate_switch_stops_and_joins(self):
        binary = Path(os.environ.get('CHILO_UCI_TEST_BINARY', ROOT / 'build/release-avx2/chilo'))
        if not binary.exists():
            self.skipTest('build AVX2 chilo first')
        text = 'position startpos moves g1f3 g8f6 f3g1 f6g8\ngo depth 60\nsetoption name LMR value log_quiet\ngo depth 60\nsetoption name LMR value legacy\nisready\nquit\n'
        result = subprocess.run([str(binary), '--async-search'], input=text, text=True, capture_output=True, timeout=10, check=True)
        self.assertIn('readyok', result.stdout)
        self.assertEqual(result.stdout.count('bestmove '), 2)


if __name__ == '__main__':
    unittest.main()
