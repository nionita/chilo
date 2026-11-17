import pathlib,json,chess,chess.pgn,chess.syzygy
p=pathlib.Path(__file__).resolve().parent;cases=json.loads((p/'cases.json').read_text());rows=[];pgns=[]
with chess.syzygy.open_tablebase('/home/nicu/Tune/syzygy/3-piece') as tb:
 for line in (p/'run/games.jsonl').read_text().splitlines():
  g=json.loads(line)['game'];c=cases[g['opening_index']];b=chess.Board(g['fen']);strong=c['strong_color']=='white';pg=chess.pgn.Game();pg.setup(b);pg.headers['Event']=c['material']+' '+c['name']+' WDL4';pg.headers['White']='g4t4 WDL4';pg.headers['Black']='g4t4 WDL4';node=pg;first_loss=None;strongmoves=0
  for ply,m in enumerate(g['moves'],1):
   move=chess.Move.from_uci(m['uci']);assert move in b.legal_moves
   strongmoves+=b.turn==strong;node=node.add_variation(move);node.comment=f"score_stm={m['score']} depth={m['depth']} nodes={m['nodes']} tb_hits={m['tb_hits']}"
   b.push(move)
   # Theoretical reset-clock WDL is diagnostic only at nonzero actual clocks.
   wdl=tb.probe_wdl(b)*(1 if b.turn==strong else -1)
   if wdl!=2 and first_loss is None:first_loss={'ply':ply,'wdl_strong_side_reset_clock':wdl,'fen':b.fen()}
  outcome=b.outcome(claim_draw=True);assert outcome is not None or g['reason']=='maxmoves'
  if g['reason']=='checkmate':assert b.is_checkmate()
  if g['reason']=='fifty_move':assert b.is_fifty_moves()
  if g['reason']=='insufficient_material':assert b.is_insufficient_material()
  if g['reason']=='threefold_repetition':assert b.is_repetition(3)
  pg.headers['Result']=outcome.result() if outcome else '1/2-1/2';pg.headers['Termination']=g['reason'];pgns.append(str(pg))
  rows.append({'material':c['material'],'case':c['name'],'game':g['index']+1,'reason':g['reason'],'strong_won':outcome is not None and outcome.winner==strong,'strong_moves':strongmoves,'plies':len(g['moves']),'tb_hits':sum(m['tb_hits'] for m in g['moves']),'initial_tb_hits':g['moves'][0]['tb_hits'] if g['moves'] else 0,'first_loss_of_reset_clock_win':first_loss,'elapsed_ms':g['elapsed_ms']})
(p/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');(p/'games.pgn').write_text('\n\n'.join(pgns)+'\n')
for r in rows:print(r['game'],r['material'],r['case'],r['reason'],r['strong_moves'],'hits',r['tb_hits'])
print('games',len(rows))
