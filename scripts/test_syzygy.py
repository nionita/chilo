"""Real WDL integration tests. Supply CHILO_SYZYGY_PATH; tables are not vendored."""
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TABLES = Path(os.environ.get('CHILO_SYZYGY_PATH', '/home/nicu/Tune/syzygy/3-piece'))
BIN = Path(os.environ.get('CHILO_SYZYGY_BIN_DIR', ROOT / 'build/release'))
TRADE = 'r7/8/8/4k3/8/2K5/8/Q7 w - - 0 1'
ROOK = '8/8/8/4k3/8/2K5/8/R7 w - - 0 1'

@unittest.skipUnless((TABLES / 'KPvK.rtbw').exists(), 'set CHILO_SYZYGY_PATH to the three-piece WDL directory')
class Syzygy(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)

    def run_cmd(self, args, good=True):
        r = subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=90)
        self.assertEqual(r.returncode == 0, good, r.stdout+r.stderr)
        return r

    def test_cpp_search_and_adapter(self):
        self.run_cmd([BIN/'syzygy_tests',TABLES])

    def test_independent_probe_parity(self):
        import chess
        import chess.syzygy
        rng=random.Random(17112026)
        fens=[]
        for kind in [chess.PAWN,chess.KNIGHT,chess.BISHOP,chess.ROOK,chess.QUEEN]:
            n=0
            while n<100:
                b=chess.Board(None)
                for sq,piece in zip(rng.sample(range(64),3),[chess.Piece(chess.KING,True),chess.Piece(chess.KING,False),chess.Piece(kind,bool(rng.randrange(2)))]):
                    b.set_piece_at(sq,piece)
                b.turn=bool(rng.randrange(2))
                if not b.is_valid() or b.is_checkmate() or b.is_stalemate(): continue
                fens.append(b.fen()); n+=1
        with chess.syzygy.open_tablebase(str(TABLES)) as tb:
            expected=[tb.probe_wdl(chess.Board(f)) for f in fens]
        r=self.run_cmd([BIN/'syzygy_tests',TABLES,*fens])
        self.assertEqual(list(map(int,r.stdout.split())),expected)

    def test_uci_and_disable(self):
        # Drive the UCI wire directly; synchronous mode makes each go complete
        # before the following configuration command in this scripted session.
        commands=['uci','setoption name SyzygySearchPolicy value legacy',
                  f'setoption name SyzygyPath value {TABLES}','isready',
                  f'position fen {TRADE}','go depth 4',
                  'setoption name SyzygyPath value <empty>',f'position fen {TRADE}','go depth 4',
                  f'setoption name SyzygyPath value {self.path / "missing"}',
                  f'position fen {TRADE}','go depth 2','quit']
        r=subprocess.run([str(BIN/'chilo'),'--sync-search'],input='\n'.join(commands)+'\n',
                         text=True,capture_output=True,timeout=30)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertIn('option name SyzygyPath',r.stdout)
        self.assertIn('option name SyzygyProbeLimit type spin default 4 min 0 max 5',r.stdout)
        self.assertIn('option name SyzygySearchPolicy type combo default root_dtz_wdl',r.stdout)
        chunks=r.stdout.split('bestmove ')
        def last_info(chunk):
            return [line.split() for line in chunk.splitlines() if line.startswith('info depth')][-1]
        first=last_info(chunks[0]); second=last_info(chunks[1]); third=last_info(chunks[2])
        self.assertGreater(int(first[first.index('tbhits')+1]),0)
        self.assertIn('score cp 28000',chunks[0]);self.assertTrue(chunks[1].startswith('a1a8'))
        self.assertEqual(int(second[second.index('tbhits')+1]),0)
        self.assertLess(int(second[second.index('cp')+1]),28000)
        self.assertEqual(int(third[third.index('tbhits')+1]),0)
        self.assertIn('not a directory',r.stdout)

    def match(self, fens, adjudicate=True, path=None, resume=False, good=True):
        from scripts.test_selfplay_match import zero_net
        zero_net(self.path/'net.bin')
        (self.path/'book.fen').write_text('\n'.join(fens)+'\n')
        config={'schema':'chilo.selfplay_match.v1','weights':'net.bin',
                'players':[{'name':n,'parameters':{'futility_margins':[0,40,158,488,754]}} for n in ['a','b']],
                'openings':{'file':'book.fen','order':'sequential'},
                'budget':{'mode':'fixed_nodes_per_move','nodes':3000},'max_pairs':len(fens),
                'syzygy':{'path':str(path or TABLES),'probe_limit':3,'adjudicate':adjudicate},
                'adjudication':{'maxmoves':1,'resign':{'movecount':0},'draw':{'movecount':0}}}
        (self.path/'config.json').write_text(json.dumps(config))
        args=[BIN/'selfplay_collect','--match-config',self.path/'config.json','--run-dir',self.path/'run']
        if resume:args+=['--resume']
        self.run_cmd(args,good)
        return [json.loads(l)['game'] for l in (self.path/'run/games.jsonl').read_text().splitlines()]

    def test_match_adjudication_and_terminal_precedence(self):
        # Win for White, loss for Black to move, true checkmate at clock 100,
        # nonzero clock must not adjudicate, and a four-piece start must play.
        fens=[ROOK,ROOK.replace(' w ',' b '),'7k/5K2/8/8/8/8/8/7R b - - 100 1',ROOK.replace('0 1','1 1'),TRADE]
        games=self.match(fens)
        self.assertEqual([g['reason'] for g in games[:4]],['tablebase_adjudication']*4)
        self.assertEqual([g['a_score'] for g in games[:4]],[2,0,2,0])
        self.assertEqual(games[4]['reason'],'checkmate')
        self.assertGreater(len(games[6]['moves']),0)
        self.assertGreater(len(games[8]['moves']),0)
        before=(self.path/'run/games.jsonl').read_bytes()
        self.match(fens,resume=True)
        self.assertEqual(before,(self.path/'run/games.jsonl').read_bytes())

    def test_match_probing_without_adjudication(self):
        games=self.match([TRADE],adjudicate=False)
        self.assertTrue(all(g['reason']!='tablebase_adjudication' for g in games))
        self.assertTrue(all(g['moves'][0]['tb_hits']>0 for g in games))
        self.assertTrue(all(g['moves'][0]['uci']=='a1a8' for g in games))

    def test_wdl_fingerprint_rejects_changed_collection(self):
        tables=self.path/'tables';tables.mkdir()
        shutil.copyfile(TABLES/'KRvK.rtbw',tables/'KRvK.rtbw')
        self.match([ROOK],path=tables)
        shutil.copyfile(TABLES/'KQvK.rtbw',tables/'KQvK.rtbw')
        self.match([ROOK],path=tables,resume=True,good=False)

    def test_match_fingerprint_rejects_added_dtz(self):
        tables = self.path / 'tables'
        tables.mkdir()
        shutil.copyfile(TABLES / 'KRvK.rtbw', tables / 'KRvK.rtbw')
        self.match([ROOK], path=tables, adjudicate=False)
        shutil.copyfile(TABLES / 'KRvK.rtbz', tables / 'KRvK.rtbz')
        self.match([ROOK], path=tables, adjudicate=False, resume=True, good=False)

    def test_training_adjudication_and_no_sentinel_labels(self):
        book=self.path/'book.fen';book.write_text(ROOK+'\n'+TRADE+'\n'+'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1\n')
        out=self.path/'samples.csv'
        self.run_cmd([BIN/'selfplay_collect','--fen-file',book,'--output',out,
            '--syzygy-path',TABLES,'--syzygy-adjudicate','--depth','3',
            '--min-sample-depth','0','--min-sample-pieces','0','--sample-plies','0','--max-plies','8','--seed','1'])
        meta=json.loads(Path(str(out)+'.metadata.json').read_text())
        self.assertEqual(meta['termination_counts']['tablebase_adjudication'],2)
        self.assertEqual(len(meta['wdl_files']),5)
        self.assertGreater(len(out.read_text().splitlines()),1)
        for line in out.read_text().splitlines()[1:]:
            _,score,result=line.split(',');self.assertLess(abs(int(score)),28000)
            self.assertIn(int(result),[-1,0,1])
        # Nonzero-clock KRK and missing classes must play to the declared cap.
        book.write_text(ROOK.replace('0 1','5 1')+'\n')
        out=self.path/'nonzero.csv'
        self.run_cmd([BIN/'selfplay_collect','--fen-file',book,'--output',out,
            '--syzygy-path',TABLES,'--syzygy-adjudicate','--depth','1','--max-plies','1','--seed','1'])
        meta=json.loads(Path(str(out)+'.metadata.json').read_text())
        self.assertEqual(meta['termination_counts'],{'maxplies':1})

    def test_rule50_uci_and_training(self):
        commands=['uci','setoption name Rule50EvalDamping value true',
                  f'position fen {ROOK.replace("0 1", "50 1")}','go depth 1',
                  'setoption name Rule50EvalDamping value invalid','go depth 1',
                  'setoption name Rule50EvalDamping value false','go depth 1','quit']
        r=subprocess.run([str(BIN/'chilo'),'--sync-search'],input='\n'.join(commands)+'\n',
                         text=True,capture_output=True,timeout=30)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertIn('option name Rule50EvalDamping type check default false',r.stdout)
        self.assertIn('invalid Rule50EvalDamping value',r.stdout)
        self.assertIn('rule50_eval_damping true',r.stdout)
        self.assertIn('rule50_eval_damping false',r.stdout)
        book=self.path/'book.fen';book.write_text(ROOK.replace('0 1','50 1')+'\n')
        out=self.path/'damped.csv'
        self.run_cmd([BIN/'selfplay_collect','--fen-file',book,'--output',out,
                      '--rule50-eval-damping','--depth','1','--max-plies','4',
                      '--min-sample-depth','0','--min-sample-pieces','0',
                      '--skip-draw-near-fifty','0','--sample-plies','0','--seed','1'])
        self.assertTrue(json.loads(Path(str(out)+'.metadata.json').read_text())['rule50_eval_damping'])
        lines=out.read_text().splitlines()[1:]
        self.assertTrue(lines)
        for line in lines:
            fen,score,_=line.split(',')
            raw=self.run_cmd([BIN/'eval_fen',fen]).stdout.strip()
            self.assertEqual(int(score),int(raw))

    def test_partial_tables_and_failure(self):
        tables=self.path/'tables';tables.mkdir();shutil.copyfile(TABLES/'KRvK.rtbw',tables/'KRvK.rtbw')
        r=self.run_cmd([BIN/'syzygy_tests',tables,ROOK,ROOK.replace('R7','Q7')])
        self.assertEqual(r.stdout.split(),['2','99'])
        book=self.path/'book.fen';book.write_text(ROOK+'\n')
        out=self.path/'out.csv'
        self.run_cmd([BIN/'selfplay_collect','--fen-file',book,'--output',out,'--syzygy-path',self.path/'missing'],False)
        self.assertFalse(out.exists())

if __name__=='__main__':unittest.main()
