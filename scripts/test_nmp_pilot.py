import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import run_nmp_depth_pilot as pilot


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.config={'schema':'chilo.nmp_depth_pilot.v1','input':'roots.fen','weights':'net',
                     'depths':[10,12],'node_cap':100,'timeout_s':1,
                     'candidates':[{'id':'control','engine':'engine'},{'id':'g0','engine':'engine'}]}
        (self.root/'roots.fen').write_text('8/8/8/8/8/2k5/8/K7 w - - 0 1\n'*2)
        (self.root/'engine').write_text('binary');(self.root/'net').write_text('weights')
        self.path=self.root/'config.json';self.path.write_text(json.dumps(self.config))
        self.run_dir=self.root/'run'
        pilot.STOP_REQUESTED=False

    def success(self,*args,**kwargs):
        return {'status':'complete','last_iteration':{'nodes':10,'depth':args[3]},'elapsed_s':.01}

    def test_sum_and_no_reexecution_on_resume(self):
        with mock.patch.object(pilot,'search',side_effect=self.success) as search:
            pilot.run(self.path,self.run_dir)
            self.assertEqual(search.call_count,8)
            pilot.run(self.path,self.run_dir,resume=True)
            self.assertEqual(search.call_count,8)
        rows=json.loads((self.run_dir/'results.json').read_text())['cells']
        self.assertTrue(all(r['objective_valid'] and r['total_nodes']==20 for r in rows))

    def test_process_protocol_and_watchdog(self):
        fake=self.root/'fake-engine'
        fake.write_text('#!/usr/bin/env python3\nimport sys\n'
                        'for line in sys.stdin:\n'
                        ' if line.startswith("go "):\n'
                        '  print("info depth 10 score cp 23 nodes 456 time 2 nps 228000 null_try 7 null_cut 5")\n'
                        '  print("bestmove a1a2",flush=True)\n'
                        ' if line.startswith("quit"): break\n')
        fake.chmod(0o755)
        r=pilot.search(fake,self.root/'net','fen',10,1000,2,watch_parent=True)
        self.assertEqual(r['status'],'complete')
        self.assertEqual(r['last_iteration']['nodes'],456)
        self.assertEqual(r['last_iteration']['null_cut'],5)
        r=pilot.search(fake,self.root/'net','fen',12,1000,2)
        self.assertEqual(r['status'],'incomplete_depth')
        fake.write_text('#!/usr/bin/env python3\nimport time\ntime.sleep(5)\n')
        self.assertEqual(pilot.search(fake,self.root/'net','fen',10,1000,.05)['status'],'timeout')

    def test_failed_depth_does_not_get_partial_objective(self):
        with mock.patch.object(pilot,'search',return_value={'status':'incomplete_depth','elapsed_s':0}):
            pilot.run(self.path,self.run_dir)
        rows=json.loads((self.run_dir/'results.json').read_text())['cells']
        self.assertTrue(all(not r['objective_valid'] and r['total_nodes'] is None for r in rows))
        self.assertTrue(all(r['counts']['skipped_after_cell_failure']==1 for r in rows))

    def test_torn_tail_resume_and_changed_artifact(self):
        with mock.patch.object(pilot,'search',side_effect=self.success):pilot.run(self.path,self.run_dir)
        with (self.run_dir/'records.jsonl').open('ab') as f:f.write(b'{"torn":')
        pilot.run(self.path,self.run_dir,resume=True)
        self.assertEqual(len(pilot.recover(self.run_dir/'records.jsonl')),8)
        (self.root/'engine').write_text('changed binary')
        with self.assertRaisesRegex(ValueError,'contract mismatch'):pilot.run(self.path,self.run_dir,resume=True)

    def test_stop_and_checksum(self):
        self.run_dir.mkdir();(self.run_dir/'STOP').touch()
        with mock.patch.object(pilot,'search') as search:
            pilot.run(self.path,self.run_dir,resume=True);search.assert_not_called()
        (self.run_dir/'STOP').unlink()
        with mock.patch.object(pilot,'search',side_effect=self.success):pilot.run(self.path,self.run_dir,resume=True)
        journal=self.run_dir/'records.jsonl'
        journal.write_bytes(journal.read_bytes().replace(b'"nodes":10',b'"nodes":11',1))
        with self.assertRaisesRegex(ValueError,'corrupt'):pilot.run(self.path,self.run_dir,resume=True)

    def test_shutdown_failure_is_not_committed(self):
        def interrupted(*args,**kwargs):
            pilot.STOP_REQUESTED=True
            return {'status':'engine_error','elapsed_s':0}
        with mock.patch.object(pilot,'search',side_effect=interrupted):pilot.run(self.path,self.run_dir)
        self.assertEqual(pilot.recover(self.run_dir/'records.jsonl'),[])
        self.assertEqual(json.loads((self.run_dir/'status.json').read_text())['status'],'interrupted')


class SamplerTests(unittest.TestCase):
    def test_root_is_before_move_and_mate_excluded(self):
        import chess
        import sample_nmp_roots as sampler
        pgns=[]
        for fen,move in ((chess.STARTING_FEN,'e4'),
                         ('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 3 2','d4'),
                         ('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 5 3','c4'),
                         ('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 7 4','Nf3')):
            pgns.append(f'[Result "1-0"]\n[SetUp "1"]\n[FEN "{fen}"]\n\n1. {move} {{+0.10/4 0s}} e5 {{-M3/4 0s}} 1-0\n\n')
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'games.pgn';path.write_text(''.join(pgns))
            pools,counts=sampler.collect(path,1,20261029)
            self.assertEqual(counts['mate_scored'],4)
            self.assertEqual(counts['eligible'],4)
            for pool in pools.values():
                self.assertEqual(len(pool.items),1)
                self.assertEqual(pool.items[0]['ply'],1)
                self.assertEqual(chess.Board(pool.items[0]['fen']).piece_at(chess.E2),chess.Piece(chess.PAWN,chess.WHITE))


if __name__=='__main__':unittest.main()
