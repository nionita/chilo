from engine import *
roots=json.load(open('roots.json'))
def judge(job):
    i,moves=job
    r=roots[i]
    path=Path(f'extra/{i:04}.json')
    if path.exists():
        assert set(json.load(open(path)))==set(moves)
        return
    b=chess.Board(r['start_fen'])
    for u in r['history']:b.push_uci(u)
    assert b.fen(en_passant='fen')==r['fen']
    with UciEngine(Path('stockfish-16').resolve(),{'Threads':1,'Hash':64}) as e:
        scores={u:[reference_search(e,b,b.turn,chess.engine.Limit(nodes=k),b.parse_uci(u)) for k in (200000,1000000)] for u in moves}
    save(path,scores)
with ThreadPoolExecutor(6) as pool:list(pool.map(judge,json.load(open('todo.json'))))
