"""Fresh phase-balanced confirmation sample. Run outside measured directories."""
from pathlib import Path
import random
import sys
import json
import chess
from pipeline import package, encode, sha, require

SEED = 20261223
PHASES = ('opening','middlegame','endgame')


def key(fen):
    return chess.Board(fen).epd()


def build(out):
    base = out.parent
    home = Path.home()
    old = base/'cloud-packages/chilo-fp-10k-20261221'
    _,prior = package(old)
    excluded = {str(old/'roots.json'):sha((old/'roots.json').read_bytes())}
    for pattern in ['futility-*202612*/roots.json','futility-*202612*/validation.json',
                    'futility-root-distance*pilot-20261217/receipt.json']:
        for path in sorted(base.glob(pattern)):
            raw = path.read_bytes()
            r = json.loads(raw)
            rows = r.get('roots',[]) if isinstance(r,dict) else r
            if rows:
                prior.extend(rows)
                excluded[str(path)] = sha(raw)
    blocked = {key(f) for f in {r[k] for r in prior for k in ('fen','start_fen')}}
    book = home/'fastchess/sprt-runs/g4-d3-0-vs-d2-300-20261221/openings.epd'
    blocked.update(map(key,book.read_text().splitlines()))
    excluded[str(book)] = sha(book.read_bytes())
    print('blocked',len(blocked))
    rng = random.Random(SEED)
    store = home/'Tune/search-matches'
    sources = {}
    pool = {}
    for f in sorted(store.glob('runs/bo-d5-1500p-compact01/measurements/*/match/games.jsonl'))+sorted(store.glob('evidence/measurements/*/games.jsonl')):
        raw = f.read_bytes()
        sources[str(f)] = sha(raw)
        for i,line in enumerate(raw.splitlines(keepends=True)):
            if i%2==0:
                color = rng.randrange(2)
            if i%2!=color:
                continue
            g = json.loads(line)['game']
            k = key(g['fen'])
            if k not in blocked and k not in pool:
                pool[k] = (g['fen'],[m['uci'] for m in g['moves']],str(f),i,sha(line))
    print('fresh unique starts',len(pool))
    starts = set(pool)
    games = list(pool.values())
    rng.shuffle(games)
    groups = {p:[] for p in PHASES}
    for j,(start,moves,path,index,digest) in enumerate(games):
        b = chess.Board(start)
        choices = {p:[] for p in PHASES}
        for t,u in enumerate(moves,1):
            b.push_uci(u)
            n = b.occupied.bit_count()
            if t<=20 and n>=26:
                choices['opening'].append(t)
            elif t>=16 and 13<=n<=25:
                choices['middlegame'].append(t)
            elif 5<=n<=12:
                choices['endgame'].append(t)
        for phase in sorted(PHASES,key=lambda p:len(groups[p])):
            if not choices[phase] or len(groups[phase])>=6666:
                continue
            t = rng.choice(choices[phase])
            a = b.copy()
            while len(a.move_stack)>t:
                a.pop()
            k = a.epd()
            if k in blocked or k in starts or a.legal_moves.count()<2 or a.is_game_over(claim_draw=True):
                continue
            blocked.add(k)
            groups[phase].append(dict(id=f'fresh-{phase}-{len(groups[phase]):05d}',phase=phase,
                start_fen=start,history=moves[:t],fen=a.fen(en_passant='fen'),source=[path,index,digest]))
            break
        if j%3000==0:
            print(j,[len(g) for g in groups.values()])
        if min(map(len,groups.values()))>=6666:
            break
    size = min(map(len,groups.values()))
    print('groups',list(map(len,groups.values())),'balanced',size*3)
    roots = []
    for g in groups.values():
        rng.shuffle(g)
    for triplet in zip(*groups.values()):
        batch = list(triplet)
        rng.shuffle(batch)
        roots.extend(batch)
    require(roots and len({key(r['start_fen']) for r in roots})==len(roots),'starts')
    (out/'provenance.json').write_bytes(encode(dict(seed=SEED,excluded=excluded,sources=sources)))
    (out/'roots.jsonl').write_bytes(b''.join(encode(r)+b'\n' for r in roots))


if __name__=='__main__':
    build(Path(sys.argv[1]))
