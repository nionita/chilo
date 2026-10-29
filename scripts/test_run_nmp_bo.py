import copy
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0,os.environ.get('CHILO_TINIBO_ROOT',str(Path(__file__).resolve().parents[2]/'tinibo')))
import run_nmp_bo as bo


class BOTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'run'
        self.config={'schema':bo.SCHEMA,'bounds':[[-400,400],[5,30],[2,4]],'seed':7,
                     'positions':2,'depth':12,'bo_points':24,'node_cap':10000,'timeout_s':1}
        self.config['bootstrap']=bo.design(7,self.config['bounds'])
        self.env={'source_dir':Path(self.tmp.name),'weights':Path(self.tmp.name)/'net'}
        self.identity={'inputs':{'input':'fens','weights':'net'},'source':{'source':'a'},'compiler':{'path':'cc'}}
        self.cpath=Path(self.tmp.name)/'config.json';self.cpath.write_text('{}')
        bo.STOP=False

    def context(self):
        return mock.patch.object(bo,'read_config',return_value=(self.config,self.env,['fen1','fen2'],'cc',self.identity))

    def test_bootstrap_coverage_and_pool(self):
        d=self.config['bootstrap']
        self.assertEqual(len(d),24);self.assertEqual(len({tuple(p) for p in d}),24)
        for b in (2,3,4):
            plane=[p for p in d if p[2]==b]
            self.assertEqual(len(plane),8)
            for corner in ((-400,5),(-400,30),(400,5),(400,30)):
                self.assertIn([*corner,b],plane)
        pool=bo.pool(self.config['bounds'],{tuple(p) for p in d})
        self.assertEqual(len(pool),62478-24)

    def test_position_resume_and_reserved_point(self):
        def search(*args,**kwargs):
            (self.root/'STOP').touch()
            return {'status':'complete','last_iteration':{'nodes':100,'depth':12},'elapsed_s':.01,'stderr':''}
        with self.context(),mock.patch.object(bo,'build_engine',return_value=(Path('/fake'),'hash')),\
             mock.patch.object(bo.pilot,'search',side_effect=search) as call:
            bo.run(self.cpath,self.root)
            state=json.loads((self.root/'state.json').read_text())
            self.assertEqual(len(state['completed']),0)
            pending=copy.deepcopy(state['pending'])
            with (self.root/'measurements/0000/records.jsonl').open('ab') as f:f.write(b'{"torn":')
            (self.root/'STOP').unlink()
            bo.run(self.cpath,self.root,resume=True)
            self.assertEqual(call.call_count,2) # first root not searched again
            state=json.loads((self.root/'state.json').read_text())
            self.assertEqual(state['completed'][0]['params'],pending['params'])
            self.assertEqual(state['completed'][0]['nodes'],200)
            self.assertEqual(state['completed'][0]['y'],math.log(200))
            self.assertIsNone(state['pending'])
            bo.run(self.cpath,self.root,resume=True)
            self.assertEqual(call.call_count,2) # persistent STOP respected
        with self.context():
            bo.run(self.cpath,self.root,resume=True,extend=48)
        self.assertEqual(json.loads((self.root/'limits.json').read_text())['bo_points'],48)
        self.identity['inputs']['weights']='changed'
        with self.context(),self.assertRaisesRegex(ValueError,'mismatch'):
            bo.run(self.cpath,self.root,resume=True)

    def test_invalid_point_has_no_objective(self):
        self.root.mkdir()
        pending={'index':0,'params':self.config['bootstrap'][0],'phase':'bootstrap','proposal':None}
        with mock.patch.object(bo,'build_engine',return_value=(Path('/fake'),'hash')),\
             mock.patch.object(bo.pilot,'search',return_value={'status':'incomplete_depth','last_iteration':None,'elapsed_s':0}):
            r=bo.evaluate(self.root,pending,self.config,self.env,['a','b'],'cc',self.identity)
        self.assertFalse(r['valid']);self.assertIsNone(r['nodes']);self.assertIsNone(r['y'])
        self.assertEqual(r['positions_done'],1)

    def test_checkpoint_model_and_pending_validation(self):
        state={'schema':bo.SCHEMA,'completed':[],'pending':None,'optimizer':bo.optimizer(self.config).get_state()}
        bo.validate_state(state,self.config)
        state['pending']={'index':0,'params':[999,10,3]}
        with self.assertRaises(ValueError):bo.validate_state(state,self.config)
        state['pending']=None
        state['optimizer']['settings']['kappa']=1.0
        with self.assertRaisesRegex(ValueError,'settings'):bo.validate_state(state,self.config)

    def test_ask_checkpoint_replay_excludes_measured(self):
        c=copy.deepcopy(self.config)
        # A small, explicit finite pool qualifies the API and v4 replay without fitting real engines.
        opt=bo.optimizer(c)
        for x in c['bootstrap']:
            opt.tell(x,(x[0]/400)**2+((x[1]-15)/15)**2+(x[2]-3)**2,noise_variance=0.)
        small=bo.np.asarray([[0,15,3],[20,16,3],[-100,10,2]],dtype=float)
        state=opt.get_state()
        a=opt.ask(candidates=small,return_info=True)
        b=bo.BayesianOptimizer.from_state(state).ask(candidates=small,return_info=True)
        self.assertEqual(a.x.tolist(),b.x.tolist())
        self.assertEqual(a.mean,b.mean)
        self.assertNotIn(a.x.tolist(),c['bootstrap'])


if __name__=='__main__':unittest.main()
