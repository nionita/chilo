from engine import *
out=Path('judge4m')
out.mkdir(exist_ok=True)
roots={r['id']:r for r in json.load(open('roots.json'))['roots']}
contract=[sha(f) for f in ('stockfish-16','engine.py','deep.py','roots.json','results.sha256')]
def judge(job):
    key,moves=job
    path=out/(key+'.json')
    if path.exists():
        assert json.load(open(path))['contract']==contract
        return
    r=roots[key]
    b=chess.Board(r['start_fen'])
    for u in r['history']:b.push_uci(u)
    assert b.fen(en_passant='fen')==r['fen']
    with UciEngine(Path('stockfish-16').resolve(),{'Threads':1,'Hash':64}) as e:
        scores={u:reference_search(e,b,b.turn,chess.engine.Limit(nodes=4000000),b.parse_uci(u)) for u in sorted(moves)}
    save(path,dict(contract=contract,scores=scores))
jobs=[]
for p in sorted(Path('validation').glob('*.json')):
    r=json.load(open(p))
    moves={r['lanes'][k]['fixed'][2] for k in ['2+','2-450']}
    if len(moves)==2:jobs.append((r['id'],moves))
assert len(jobs)==33
with ThreadPoolExecutor(5) as pool:
    for i,f in enumerate(as_completed([pool.submit(judge,j) for j in jobs])):
        f.result()
        print(i+1,'/',len(jobs),flush=True)
