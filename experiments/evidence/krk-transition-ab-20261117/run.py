import pathlib,json,subprocess,hashlib,chess
p=pathlib.Path(__file__).resolve().parent
exe=pathlib.Path('build/release-avx2/chilo').resolve();net=pathlib.Path('/home/nicu/Tune/nmp/artifacts/chilo-g4t4-64x8.bin');tb=pathlib.Path('/home/nicu/Tune/syzygy/3-piece')
assert hashlib.sha256(net.read_bytes()).hexdigest()=='3ff2e4047e308f714e2f970fdd2146f71d26108a0491744c53b7f0417d7c1d0e'
b=chess.Board('n7/8/8/4k3/8/2K5/8/R7 w - - 0 1');cases=[]
for mirrored in [False,True]:
 for strong_turn in [True,False]:
  board=b.mirror() if mirrored else b.copy();board.turn=(chess.BLACK if mirrored else chess.WHITE) if strong_turn else (chess.WHITE if mirrored else chess.BLACK)
  assert board.is_valid();cases.append({'id':('black_rook' if mirrored else 'white_rook')+('_strong_turn' if strong_turn else '_weak_turn'),'fen':board.fen()})
rows=[]
for case in cases:
 for enabled in [False,True]:
  commands=['uci','setoption name LMR value log_quiet']
  if enabled:commands+=['setoption name SyzygyPath value '+str(tb)]
  commands+=['isready','position fen '+case['fen'],'go nodes 120000','quit']
  r=subprocess.run(['nice','-n','10',str(exe),'--sync-search','--weights',str(net)],input='\n'.join(commands)+'\n',text=True,capture_output=True,check=True,timeout=30)
  (p/(case['id']+('_wdl' if enabled else '_off')+'.log')).write_text(r.stdout+r.stderr)
  info=[s for s in r.stdout.splitlines() if s.startswith('info depth')][-1].split();best=[s.split()[1] for s in r.stdout.splitlines() if s.startswith('bestmove')][-1]
  board=chess.Board(case['fen']);move=chess.Move.from_uci(best);assert move in board.legal_moves
  row={**case,'wdl':enabled,'bestmove':best,'san':board.san(move),'score_type':info[info.index('score')+1],'score':int(info[info.index('score')+2]),'depth':int(info[2]),'nodes':int(info[info.index('nodes')+1]),'tbhits':int(info[info.index('tbhits')+1]),'pv':info[info.index('pv')+1:]}
  rows.append(row);print(row,flush=True)
receipt={'source':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'exe_sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'net_sha256':hashlib.sha256(net.read_bytes()).hexdigest(),'nodes':120000,'workers':1,'settings':'LMR log_quiet; remaining pruning defaults; only SyzygyPath differs','cases':rows}
(p/'results.json').write_text(json.dumps(receipt,indent=2)+'\n')
