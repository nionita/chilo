"""Independent legality, termination, budget, contract and recovery checks."""
import collections,hashlib,json,subprocess,sys
from pathlib import Path
import chess
import chess.pgn
p=Path(__file__).resolve().parent;receipt=json.loads((p/'receipt.json').read_text());cases=json.loads((p/'cases.json').read_text());sha=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest();rows=[];pgns=[];audit=Path(receipt['executable']).parents[2]/'audit';audit.mkdir(exist_ok=True)
for run in receipt['runs']:
 label=run['id']
 if '--partial' in sys.argv and not (p/f'{label}-results.json').exists():continue
 config=json.loads(Path(run['config']).read_text());native=Path(run['run_dir']);manifest=json.loads((p/f'{label}-manifest.json').read_text());contract=manifest['contract']
 assert contract['source_revision']==receipt['source_commit']
 assert contract['executable']['sha256']==receipt['executable_sha256']
 assert contract['weights']['sha256']==receipt['weights_sha256']
 assert hashlib.sha256(json.dumps(contract,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()==manifest['contract_sha256']
 assert json.loads((p/f'{label}-priority.json').read_text())['nice']==10
 for i,player in enumerate(contract['settings']['players']):assert player['parameters']['rule50_eval_damping']==run['damping'][i]
 assert contract['settings']['syzygy']['probe_limit']==(4 if run['tb'] else 0)
 reasons=collections.Counter();total_nodes=tb_probes=tb_hits=tb_cutoffs=plies=0;details=[]
 lines=(p/f'{label}-games.jsonl').read_text().splitlines();assert len(lines)==10
 for index,line in enumerate(lines):
  entry=json.loads(line);g=entry['game'];canonical=json.dumps(g,sort_keys=True,separators=(',',':'),ensure_ascii=False)
  assert hashlib.sha256(canonical.encode()).hexdigest()==entry['sha256']
  assert g['index']==index and g['pair']==index//2 and g['opening_index']==index//2 and g['white_player']==index%2
  assert g['fen']==cases[index//2]['fen']
  b=chess.Board(g['fen']);pg=chess.pgn.Game();pg.setup(b);pg.headers['Event']=label+' '+cases[index//2]['name'];pg.headers['White']=config['players'][g['white_player']]['name'];pg.headers['Black']=config['players'][1-g['white_player']]['name'];node=pg;side_nodes=[0,0]
  for m in g['moves']:
   player=g['white_player'] if b.turn else 1-g['white_player'];assert m['player']==player
   move=chess.Move.from_uci(m['uci']);assert move in b.legal_moves,(label,index,m,b.fen())
   assert 0<=m['completed_nodes']<=m['nodes']<=120000,(label,index,m['nodes'])
   assert m['depth']>=1
   assert 0<=m['tb_cutoffs']<=m['tb_hits']<=m['tb_probes']
   if not run['tb']:assert m['tb_probes']==m['tb_hits']==m['tb_cutoffs']==0
   side_nodes[player]+=m['nodes'];total_nodes+=m['nodes'];tb_probes+=m['tb_probes'];tb_hits+=m['tb_hits'];tb_cutoffs+=m['tb_cutoffs'];plies+=1
   node=node.add_variation(move);node.comment=f"score_stm={m['score']} depth={m['depth']} nodes={m['nodes']} tb_hits={m['tb_hits']} player={player} damping={run['damping'][player]}";b.push(move)
  assert side_nodes==g['nodes']
  reason=g['reason'];checks={'checkmate':b.is_checkmate(),'stalemate':b.is_stalemate(),'insufficient_material':b.is_insufficient_material(),'fifty_move':b.is_fifty_moves() and not b.is_checkmate(),'threefold_repetition':b.is_repetition(3),'maxmoves':len(g['moves'])==400}
  assert reason in checks and checks[reason],(label,index,reason,b.fen())
  white_result=(1 if b.turn==chess.BLACK else -1) if reason=='checkmate' else 0
  assert g['a_score']==1+(white_result if g['white_player']==0 else -white_result)
  pg.headers['Result']=('1-0' if white_result==1 else '0-1') if white_result else '1/2-1/2';pg.headers['Termination']=reason;pgns.append(str(pg));reasons[reason]+=1
  details.append({'game':index+1,'case':cases[index//2]['name'],'reason':reason,'plies':len(g['moves']),'white_result':white_result,'tb_hits':sum(m['tb_hits'] for m in g['moves'])})
 if run['tb']:assert tb_hits>0 and sum(d['tb_hits'] for d in details if d['case']=='knight_sacrifice')>0
 result=json.loads((p/f'{label}-results.json').read_text());assert result['completed_games']==10 and result['pairs']==5 and result['status']=='max_pairs' and result['total_nodes']==total_nodes
 before=sha(native/'games.jsonl');rejections=[];recovery={}
 resumed=subprocess.run([receipt['executable'],'--match-config',run['config'],'--run-dir',str(native),'--resume'],capture_output=True,text=True,check=True,timeout=30)
 assert sha(native/'games.jsonl')==before
 recovery['unchanged_resume']={'returncode':resumed.returncode,'journal_sha256_before':before,'journal_sha256_after':sha(native/'games.jsonl'),'stdout':resumed.stdout,'stderr':resumed.stderr}
 for field in ['damping','tb']:
  changed=json.loads(json.dumps(config))
  if field=='damping':changed['players'][0]['parameters']['rule50_eval_damping']=not run['damping'][0]
  else:changed['syzygy']={'path':'' if run['tb'] else receipt['tables_path'],'probe_limit':0 if run['tb'] else 4,'adjudicate':False}
  temp=audit/f'{label}-changed-{field}.json';temp.write_text(json.dumps(changed))
  r=subprocess.run([receipt['executable'],'--match-config',str(temp),'--run-dir',str(native),'--resume'],capture_output=True,text=True,timeout=30)
  assert r.returncode!=0 and 'resume contract mismatch' in r.stderr,(label,field,r.stdout,r.stderr)
  assert sha(native/'games.jsonl')==before
  rejections.append(field)
  recovery['changed_'+field]={'returncode':r.returncode,'stderr':r.stderr,'journal_sha256_after':sha(native/'games.jsonl')}
 (p/f'{label}-recovery-checks.json').write_text(json.dumps(recovery,indent=2)+'\n')
 row={'run':label,'tb':run['tb'],'damping':run['damping'],'games':10,'plies':plies,'total_nodes':total_nodes,'tb_probes':tb_probes,'tb_hits':tb_hits,'tb_cutoffs':tb_cutoffs,'reasons':dict(reasons),'terminal_resume_verified':True,'changed_contract_rejected':rejections,'games_detail':details};rows.append(row);print(label,'PASS',dict(reasons),'TB hits',tb_hits,flush=True)
complete=len(rows)==len(receipt['runs']);name='verification.json' if complete else 'verification-partial.json'
(p/name).write_text(json.dumps({'all_passed':True,'suite_complete':complete,'total_games':sum(r['games'] for r in rows),'runs':rows},indent=2)+'\n')
if complete:(p/'games.pgn').write_text('\n\n'.join(pgns)+'\n')
print('Verified',len(rows)*10,'games and',len(rows)*2,'changed-contract rejections; suite_complete='+str(complete))
