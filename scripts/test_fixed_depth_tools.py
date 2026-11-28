"""Bounded synthetic UCI processes; no production searches or games."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixed_depth_common as common
import run_fixed_depth_node_matrix as matrix
import benchmark_fixed_depth as benchmark

FAKE = '''#!/usr/bin/env python3
import sys, time
options = {}
mode = sys.argv[1] if len(sys.argv)>1 and sys.argv[1]!='--weights' else 'normal'
for raw in sys.stdin:
    line=raw.strip()
    if line=='uci':
        print('option name LMR type combo default legacy var legacy var log_quiet')
        print('option name LMRPVPolicy type combo default exclude var exclude var subtract_one_before_clip var subtract_one_after_clip')
        print('option name Hash type spin default 16 min 1 max 1024')
        print('uciok', flush=True)
    elif line.startswith('setoption name '):
        name, value = line[15:].split(' value ')
        options[name]=value
    elif line=='isready':
        print('readyok', flush=True)
    elif line.startswith('go depth '):
        depth=int(line.split()[-1])
        if mode=='timeout': time.sleep(5)
        if mode=='incomplete': depth-=1
        if mode=='diagnostic': print('info string invalid option', flush=True)
        if mode=='stderr': sys.stderr.write('x'*100000); sys.stderr.flush()
        pv=options.get('LMRPVPolicy','exclude')!='exclude'
        print('info depth %d score cp %d nodes %d time 2 nps 5000 ttprobes 7 tthits 3 qttprobes 5 qtthits 1 lmr_reductions 5 lmr_pv_reductions %d lmr_pv_researches 1 lmr_pv_clip_limited 2 pv e2e4' % (depth, 2 if pv else 1, 8 if pv else 10, 3 if pv else 0), flush=True)
        print('bestmove '+('d2d4' if pv else 'e2e4'), flush=True)
    elif line=='quit': break
'''


class ProcessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.engine = self.root / 'engine'
        self.engine.write_text(FAKE)
        self.engine.chmod(0o755)

    def test_options_scores_counters_and_large_stderr(self):
        result = common.search([sys.executable, self.engine, 'stderr'], 'position startpos', 4,
                               {'LMR': 'log_quiet', 'LMRPVPolicy': 'subtract_one_after_clip'})
        self.assertEqual(result['nodes'], 8)
        self.assertEqual(result['score'], 2)
        self.assertEqual(result['bestmove'], 'd2d4')
        self.assertEqual(result['lmr_pv_reductions'], 3)
        self.assertEqual([result[key] for key in ('ttprobes', 'tthits', 'qttprobes', 'qtthits')],
                         [7, 3, 5, 1])
        self.assertEqual(result['applied_options']['LMR'], 'log_quiet')

    def test_unsupported_option_invalid_value_incomplete_and_watchdog(self):
        for options in ({'Missing': 'x'}, {'LMR': 'bad'}, {'Hash': 0}, {'Hash': 'bad'}):
            with self.subTest(options=options), self.assertRaises(common.SearchError):
                common.search([sys.executable, self.engine], 'position startpos', 4, options)
        for mode in ('timeout', 'incomplete', 'diagnostic'):
            with self.subTest(mode=mode), self.assertRaises(common.SearchError) as caught:
                common.search([sys.executable, self.engine, mode], 'position startpos', 4, timeout=.3)
            self.assertIn('stdout_tail', caught.exception.evidence)

    def test_additive_metrics_and_comparison(self):
        result = common.search([sys.executable, self.engine], 'position startpos', 4)
        totals = {}
        common.add_totals(totals, result)
        self.assertEqual(totals['nodes'], 10)
        for key in ('nps', 'score', 'depth'):
            self.assertNotIn(key, totals)
        other = common.search([sys.executable, self.engine], 'position startpos', 4,
                              {'LMRPVPolicy': 'subtract_one_after_clip'})
        comparison = common.compare_records([result], [other])
        self.assertEqual(comparison['total_nodes_ratio'], .8)
        self.assertEqual(comparison['bestmove_changes'], 1)
        self.assertEqual(comparison['score_changes'], 1)

    def matrix_setup(self):
        (self.root / 'net').write_bytes(b'net')
        (self.root / 'roots.fen').write_text('7k/8/8/8/8/8/P7/K7 w - - 0 1\n')
        (self.root / 'config').mkdir()
        path = self.root / 'config/config.json'
        path.write_text(json.dumps({'schema': matrix.SCHEMA, 'fen_file': 'roots.fen', 'candidates': [
            {'id': 'base', 'engine': 'engine', 'weights': 'net', 'options': {'LMR': 'log_quiet'}},
            {'id': 'pv', 'engine': 'engine', 'weights': 'net', 'options': {
                'LMR': 'log_quiet', 'LMRPVPolicy': 'subtract_one_after_clip'}}]}))
        return path

    def test_matrix_shared_binary_single_worker_and_resume(self):
        config = self.matrix_setup()
        args = ['--config', str(config), '--depth', '4', '--workers', '1']
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(matrix.main(args), 0)
            self.assertEqual(matrix.main(args + ['--resume']), 0)
        summary = json.loads((self.root / 'run/matrix-summary.json').read_text())
        self.assertEqual(summary['comparisons']['pv']['total_nodes_ratio'], .8)
        self.assertNotIn('nps', summary['candidates'][0]['totals'])
        config_data = json.loads(config.read_text())
        config_data['candidates'][1]['options']['LMRPVPolicy'] = 'exclude'
        config.write_text(json.dumps(config_data))
        with mock.patch.object(matrix, 'run_one') as run, self.assertRaisesRegex(ValueError, 'contract mismatch'):
            matrix.main(args + ['--resume'])
        run.assert_not_called()

    def test_recovery_fingerprints_all_inputs(self):
        config = self.matrix_setup()
        args = ['--config', str(config), '--depth', '4', '--workers', '1']
        with contextlib.redirect_stdout(io.StringIO()):
            matrix.main(args)
        for filename in ('engine', 'net', 'roots.fen'):
            path = self.root / filename
            original = path.read_bytes()
            path.write_bytes(original + b'\n')
            try:
                # A blank FEN line preserves selected positions; change the position itself.
                if filename == 'roots.fen':
                    path.write_text('7k/8/8/8/8/8/P7/K7 w - - 1 1\n')
                with mock.patch.object(matrix, 'run_one') as run, self.assertRaisesRegex(ValueError, 'contract mismatch'):
                    matrix.main(args + ['--resume'])
                run.assert_not_called()
            finally:
                path.write_bytes(original)
        with self.assertRaisesRegex(ValueError, 'contract mismatch'):
            matrix.main(['--config', str(config), '--depth', '5', '--workers', '1', '--resume'])
        candidate = matrix.configured_candidates(json.loads(config.read_text()))[0]
        with mock.patch.object(matrix, 'sha256', return_value='changed'), self.assertRaisesRegex(ValueError, 'contract mismatch'):
            matrix.preflight(candidate, self.root, ['fen'], 4, True)

    def test_lock_and_corrupt_journal(self):
        with matrix.RunLock(self.root / 'lock'):
            with self.assertRaisesRegex(ValueError, 'another matrix runner'):
                with matrix.RunLock(self.root / 'lock'):
                    pass
        path = self.root / 'records'
        record = {'index': 0, 'depth': 4, 'nodes': 10, 'score': 1, 'nps': 5000}
        good = json.dumps({**record, 'sha256': common.digest(record)}) + '\n'
        path.write_text(good + '{"index":')
        self.assertEqual(matrix.recover_records(path, 4, 1), (1, {'nodes': 10}))
        self.assertEqual(path.read_text(), good)
        path.write_text(good.replace('"nodes": 10', '"nodes": 11'))
        with self.assertRaisesRegex(ValueError, 'checksum'):
            matrix.recover_records(path, 4, 1)

    def test_benchmark_shared_binary_and_failure_evidence(self):
        output = self.root / 'benchmark'
        args = ['benchmark', '--baseline', str(self.engine), '--candidate', str(self.engine),
                '--depth', '4', '--runs', '1', '--warmups', '0', '--position', 'test::position startpos',
                '--baseline-option', 'LMR=log_quiet', '--candidate-option', 'LMR=log_quiet',
                '--candidate-option', 'LMRPVPolicy=subtract_one_after_clip', '--output-dir', str(output)]
        with mock.patch.object(sys, 'argv', args), contextlib.redirect_stdout(io.StringIO()):
            benchmark.main()
        result = json.loads((output / 'benchmark_fixed_depth.json').read_text())
        self.assertEqual(result['comparison']['total_nodes_ratio'], .8)
        self.assertEqual(result['aggregate']['candidate']['total_lmr_pv_reductions'], 3)
        args[-1] = str(self.root / 'failure')
        args[args.index('LMR=log_quiet')] = 'LMR=bad'
        with mock.patch.object(sys, 'argv', args), self.assertRaises(common.SearchError):
            benchmark.main()
        self.assertTrue((self.root / 'failure/failure.json').exists())


if __name__ == '__main__':
    unittest.main()
