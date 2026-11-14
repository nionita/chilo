"""Mathematical anchors, paired-cost invariants, and read-only CLI checks."""
import contextlib
import importlib.util
import io
import json
import math
from pathlib import Path
import tempfile
import unittest

PATH = Path(__file__).resolve().parents[1] / 'skills/chilo-search-estimates/scripts/estimate.py'
SPEC = importlib.util.spec_from_file_location('estimate', PATH)
e = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(e)


class FormulaTests(unittest.TestCase):
    def test_sprt_reference_and_zero_drift(self):
        self.assertAlmostEqual(e.sprt_duration(10,0,5)['expected_stopping_games'],9475.3061776,places=5)
        normalized = e.ordinary_to_normalized(10,.0763092174505712)
        self.assertAlmostEqual(normalized,12.7951859982,places=8)
        self.assertAlmostEqual(e.sprt_duration(normalized,0,5)['expected_stopping_games'],6904.6591704,places=5)
        midpoint = e.sprt_duration(2.5,0,5)
        self.assertEqual(midpoint['estimated_h1_probability'],.5)
        self.assertAlmostEqual(midpoint['expected_stopping_games'],(math.log(19)*e.C/5)**2)

    def test_asymmetric_endpoint_probabilities_and_extreme_gains(self):
        self.assertAlmostEqual(e.sprt_duration(0,0,5,.1,.2)['estimated_h1_probability'],.1)
        self.assertAlmostEqual(e.sprt_duration(5,0,5,.1,.2)['estimated_h1_probability'],.8)
        for gain in (-10000,10000):
            result=e.sprt_duration(gain,0,5)
            self.assertTrue(math.isfinite(result['expected_stopping_games']))
            self.assertGreater(result['expected_stopping_games'],0)
            self.assertTrue(0<=result['estimated_h1_probability']<=1)

    def test_invalid_parameters(self):
        for args in [(1,5,0),(1,0,5,0,.05),(1,0,5,.8,.5),(float('nan'),0,5)]:
            with self.assertRaises(ValueError):e.sprt_duration(*args)
        for variance in (None,0,-1,.26,float('nan')):
            with self.assertRaises(ValueError):e.ordinary_to_normalized(10,variance)

    def test_runtime_uses_games_and_summed_game_time(self):
        result=e.runtime({'game_elapsed_ms':169943833,'games':13510},120000,480000,1000)
        self.assertAlmostEqual(result['projected_hours'],13.97679356855)
        self.assertAlmostEqual(e.runtime({'game_elapsed_ms':169943833,'games':13510},120000,480000,1000,2)['projected_hours'],result['projected_hours']/2)
        with self.assertRaises(ValueError):e.runtime({'game_elapsed_ms':10,'games':2,'completed_games':3},1,4,1000)


class DataTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.low=self.root/'low.jsonl';self.high=self.root/'high.jsonl'
        self.a=[{'index':0,'fen':'7k/8/8/8/8/8/P7/K7 w - - 0 1','policy':'baseline',
                 'node_budget':120000,'completed_depth':8,'last_completed_iteration_nodes':100000}]
        self.b=[{**self.a[0],'node_budget':480000,'completed_depth':10,'last_completed_iteration_nodes':400000,
                 'iterations':[{'depth':8,'nodes':100000}]}]
        self.save()

    def save(self):
        self.low.write_text(''.join(json.dumps(r)+'\n' for r in self.a))
        self.high.write_text(''.join(json.dumps(r)+'\n' for r in self.b))

    def test_known_branching_prefixes_and_zero_gain(self):
        result=e.branching(self.low,self.high,bootstrap=100,seed=1)
        self.assertEqual(result['groups']['all']['cost_ebf_geomean'],2)
        self.assertEqual(result['groups']['all']['budget_ebf'],2)
        self.assertEqual(result['bootstrap_cost_ebf_interval95'],[2,2])
        self.assertEqual(result['compatibility']['status'],'unverified')
        self.b[0].update(completed_depth=8,last_completed_iteration_nodes=100000)
        self.save();result=e.branching(self.low,self.high)
        self.assertEqual(result['groups']['all']['no_depth_gain'],1)
        self.assertIsNone(result['groups']['all']['cost_ebf_geomean'])
        self.assertIsNone(result['groups']['all']['budget_ebf'])

    def test_mismatched_positions_policy_prefix_and_incomplete_costs(self):
        for field,value in [('fen','other'),('policy','other'),('completed_depth',7),('last_completed_iteration_nodes',500000)]:
            original=dict(self.b[0]);self.b[0][field]=value;self.save()
            with self.subTest(field=field),self.assertRaises(ValueError):e.branching(self.low,self.high)
            self.b[0]=original
        self.b[0]['iterations'][0]['nodes']=99999;self.save()
        with self.assertRaisesRegex(ValueError,'prefix'):e.branching(self.low,self.high)

    def test_frozen_manifest_artifact_mutation_is_refused(self):
        paths = []
        for name, records in [('low', self.a), ('high', self.b)]:
            directory = self.root / name
            (directory / 'artifacts').mkdir(parents=True)
            artifact = directory / 'artifacts/engine'
            artifact.write_bytes(b'frozen test engine')
            (directory / 'manifest.json').write_text(json.dumps({
                'source_commit':'same-source', 'frozen_files':{'artifacts/engine':e.sha(artifact)}}))
            path = directory / 'records.jsonl'
            path.write_text(''.join(json.dumps(r)+'\n' for r in records))
            paths.append(path)
        self.assertEqual(e.branching(*paths)['compatibility']['status'],'verified')
        (self.root / 'high/artifacts/engine').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'hash mismatch'):
            e.branching(*paths)

    def test_cli_reports_gain_scale_provenance_and_refuses_overwrite(self):
        path=self.root/'out.json'
        args=['sprt','--gain','10','--gain-scale','normalized','--elo0','0','--elo1','5','--output',str(path)]
        with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(e.main(args),0)
        result=json.loads(path.read_text())
        self.assertEqual(result['scenarios'][0]['gain_scale'],'normalized')
        self.assertIn('calculator_sha256',result)
        with self.assertRaises(SystemExit):e.main(args)
        with self.assertRaises(SystemExit):e.main(['sprt','--gain','10','--gain-scale','ordinary','--elo0','0','--elo1','5'])


if __name__ == '__main__':
    unittest.main()
