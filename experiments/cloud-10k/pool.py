from pathlib import Path
import re,random,json,hashlib,chess
from collections import Counter
b=Path('..').resolve()
m=Path.home()/'fastchess'
prior=[b/x for x in ['futility-risk-2000-20261218/roots.json','futility-margin-confirm-300-20261217/roots.json','futility-root-distance-calibration-100-20261217/roots.json','futility-root-distance-depth-pilot-20261217/receipt.json','futility-root-distance-pilot-20261217/receipt.json','futility-d2-17-20261219/validation.json','futility-extra-quiet-20261220/roots.json']]
def key(f):return chess.Board(f).epd()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
prior_rows=[r for p in prior for r in json.load(open(p))['roots']]
blocked={key(r[k]) for r in prior_rows for k in ['fen','start_fen']}
book=m/'sprt-runs/g4-d3-0-vs-d2-300-20261221/openings.epd'
blocked.update(map(key,book.read_text().splitlines()))
rng=random.Random(20261221)
pool={}
sources={}
files=sorted((Path.home()/'Tune/search-matches').glob('runs/bo-d5-1500p-compact01/measurements/*/match/games.jsonl'))
files+=sorted((Path.home()/'Tune/search-matches').glob('evidence/measurements/*/games.jsonl'))
for f in files:
 sources[str(f)]=sha(f)
 for i,line in enumerate(f.open('rb')):
  if i%2!=rng.randrange(2):continue
  g=json.loads(line)['game']
  k=key(g['fen'])
  if k in blocked or k in pool:continue
  pool[k]=(g['fen'],[v['uci'] for v in g['moves']],str(f),i,hashlib.sha256(line).hexdigest())
 if len(pool)>=13000:break
 print(len(pool))
print('pool',len(pool))
games=list(pool.values())
rng.shuffle(games)
targets=dict(opening=3334,middlegame=3333,endgame=3333)
counts=Counter()
roots=[]
prov={}
for start,moves,f,i,h in games:
 board=chess.Board(start)
 choices={p:[] for p in targets}
 for j,u in enumerate(moves,1):
  board.push_uci(u)
  n=board.occupied.bit_count()
  if j<=20 and n>=26:choices['opening'].append(j)
  elif j>=16 and 13<=n<=25:choices['middlegame'].append(j)
  elif 5<=n<=12:choices['endgame'].append(j)
 for p in sorted(targets,key=lambda x:counts[x]/targets[x]):
  if counts[p]>=targets[p] or not choices[p]:continue
  j=rng.choice(choices[p])
  a=board.copy()
  while len(a.move_stack)>j:a.pop()
  k=a.epd()
  if k in blocked or k in pool or a.legal_moves.count()<2 or a.is_game_over(claim_draw=True):continue
  blocked.add(k)
  id=f'{p}-{counts[p]:04d}'
  roots.append(dict(id=id,phase=p,fen=a.fen(en_passant='fen'),history=moves[:j],start_fen=start))
  counts[p]+=1
  prov[id]=[f,i,h]
  break
 if len(roots)==10000:break
print(counts)
assert counts==targets
rng.shuffle(roots)
counts.clear()
for r in roots:
 counts[r['phase']]+=1
 r['split']='dev' if counts[r['phase']]<=2000 else 'val'
json.dump(dict(sources=sources,rows=prov,excluded={str(x):sha(x) for x in prior+[book]}),open('provenance.json','w'))
json.dump(roots,open('roots.json','w'),separators=(',',':'))
