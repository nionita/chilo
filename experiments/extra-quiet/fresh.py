import chess,chess.pgn,json,random,re,io,hashlib
from pathlib import Path
from collections import defaultdict,Counter
b=Path('..').resolve();m=Path.home()/'fastchess'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def key(f):return chess.Board(f).epd()
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
prior=[b/p for p in ['futility-risk-2000-20261218/roots.json','futility-margin-confirm-300-20261217/roots.json','futility-root-distance-calibration-100-20261217/roots.json','futility-root-distance-depth-pilot-20261217/receipt.json','futility-root-distance-pilot-20261217/receipt.json']]
prior+=[b/'futility-d2-17-20261219/validation.json']
exclude=[m/'matches'/('g4-'+s+'-vs-original-20261217')/'games.pgn' for s in ['joint','d4-376']]+[m/'sprt-runs/g4-fp30-vs-original-20261218/games.pgn']
old=[r for p in prior for r in json.load(open(p))['roots']]
blocked={key(r[k]) for r in old for k in ['fen','start_fen']}
for f in exclude:blocked.update(map(key,re.findall(r'\[FEN "([^"]+)',f.read_text())))
src=m/'sprt-runs/g4-fp1-250-vs-off-20261219/games.pgn'
games=src.read_text().split('[Event ')[1:]
groups=defaultdict(list)
for i,g in enumerate(games):
 k=key(re.search(r'\[FEN "([^"]+)',g)[1])
 if k not in blocked:groups[k].append(i)
assert len(games)==1680 and all(len(g)==2 for g in groups.values())
seed=2026122021;rng=random.Random(seed)
keys=list(groups);rng.shuffle(keys);pool=[]
for k in keys:
 i=rng.choice(groups[k]);game=chess.pgn.read_game(io.StringIO('[Event '+games[i]))
 assert not game.errors
 board=game.board();start=board.fen(en_passant='fen');hist=[];choices=defaultdict(list)
 for ply,move in enumerate(game.mainline_moves()):
  n=len(board.piece_map())
  phase='opening' if ply<=20 and n>=26 else 'middlegame' if ply>=16 and 13<=n<=25 else 'endgame' if 5<=n<=12 else None
  if phase and board.legal_moves.count()>1 and board.epd() not in blocked and not board.is_game_over():
   choices[phase].append((ply,board.fen(en_passant='fen')))
  hist.append(move.uci());board.push(move)
 pool.append((i,k,start,hist,choices))
print('eligible',len(pool),Counter(p for *_,c in pool for p in c),flush=True)
rng.shuffle(pool);pool.sort(key=lambda t:len(t[-1]))
used=set();roots=[];counts=Counter()
for i,k,start,hist,choices in pool:
 phases=list(choices);rng.shuffle(phases)
 for phase in sorted(phases,key=lambda p:counts[p]):
  if counts[phase]>=200:continue
  rng.shuffle(choices[phase])
  for ply,fen in choices[phase]:
   if key(fen) in used:continue
   board=chess.Board(start)
   for u in hist[:ply]:board.push_uci(u)
   assert board.fen(en_passant='fen')==fen
   if board.is_game_over(claim_draw=True):continue
   counts[phase]+=1;used.add(key(fen))
   roots.append(dict(id=f'validation-{phase}-{counts[phase]:03}',phase=phase,opening_id=digest(k),game_id=digest(start+' '+' '.join(hist)),source_game=i+1,start_fen=start,history=hist[:ply],fen=fen,ply=ply))
   break
  else:continue
  break
print(counts)
assert len(roots)==600 and all(len(set(r[k] for r in roots))==600 for k in ['id','game_id','opening_id','source_game'])
rng.shuffle(roots)
with open('roots.json','x') as f:json.dump(dict(seed=seed,source=str(src),inputs={str(p):sha(p) for p in prior+exclude+[src,Path(__file__)]},roots=roots),f)
