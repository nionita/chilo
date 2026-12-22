"""Supplement JSONL with unused starts from Chilo PGNs. Keep opening clusters."""
from pathlib import Path
from collections import defaultdict, Counter
import compression.zstd
import hashlib
import re
import random
import json
import sys
import chess
from independent_pool import PHASES, key
from pipeline import encode, sha, require

SEED = 2026122302


def select(out):
    rng = random.Random(SEED)
    receipt = json.loads((out/'initial/provenance.json').read_bytes())
    blocked = set()
    for path,digest in receipt['excluded'].items():
        raw = Path(path).read_bytes()
        require(sha(raw)==digest,path)
        if path.endswith('.epd'):
            blocked.update(map(key,raw.decode().splitlines()))
        else:
            rows = json.loads(raw)
            for r in rows.get('roots',[]) if isinstance(rows,dict) else rows:
                blocked.update((key(r['fen']),key(r['start_fen'])))
    starts = set(map(key,(Path.home()/'Tune/open-moves/open-moves-unique.fen').read_text().splitlines()))
    print('book starts available',len(starts-blocked))
    groups = defaultdict(list)
    primary = {p:[] for p in PHASES}
    for line in (out/'initial/roots.jsonl').read_bytes().splitlines():
        r = json.loads(line)
        s = key(r['start_fen'])
        require(s not in blocked and key(r['fen']) not in blocked,s)
        blocked.add(key(r['fen']))
        r['cohort'] = 'primary'
        groups[s].append(r)
        primary[r['phase']].append(r)
    extra = {p:[] for p in PHASES}
    book = Path.home()/'fastchess/sprt-runs'
    seen = set()
    memo = {}
    for folder in ('net-g4t4-vs-g4t1-spsa150b','nmpboot-vs-nmpctl-g4t4','c07-spsa150b','loop1-c06-p0012','loop1-c04-p0011'):
        f = book/folder/'games.pgn.zst'
        receipt['sources'][str(f)] = sha(f.read_bytes())
        raw = compression.zstd.decompress(f.read_bytes())
        games = raw.split(b'[Event ')[1:]
        order = list(range(len(games)))
        rng.shuffle(order)
        for index in order:
            game = games[index]
            fen = re.search(br'\[FEN "([^"]+)"\]',game).group(1).decode()
            if fen not in memo:
                memo[fen] = key(fen)
            s = memo[fen]
            if s not in starts or s in blocked or len(groups[s])>=3:
                continue
            text = re.sub(br'\{[^}]*\}|\d+\.+',b'',game.split(b'\n\n',1)[1]).decode().split()
            digest = sha(encode([s,text[:-1]]))
            if digest in seen:
                continue
            seen.add(digest)
            board = chess.Board(fen)
            moves = []
            choices = {p:[] for p in PHASES}
            for t,token in enumerate(text[:-1],1):
                move = board.push_san(token)
                moves.append(move.uci())
                n = board.occupied.bit_count()
                if t<=20 and n>=26:
                    choices['opening'].append(t)
                elif t>=16 and 13<=n<=25:
                    choices['middlegame'].append(t)
                elif 5<=n<=12:
                    choices['endgame'].append(t)
            cohort = 'secondary' if groups[s] else 'primary'
            dest = extra if groups[s] else primary
            for phase in sorted(PHASES,key=lambda p:len(dest[p])):
                if not choices[phase] or any(r['phase']==phase for r in groups[s]):
                    continue
                t = rng.choice(choices[phase])
                b = board.copy()
                while len(b.move_stack)>t:
                    b.pop()
                k = b.epd()
                if k in blocked or k in starts or b.legal_moves.count()<2 or b.is_game_over(claim_draw=True):
                    continue
                blocked.add(k)
                r = dict(id=f'{cohort}-{phase}-{len(dest[phase]):05d}',phase=phase,cohort=cohort,
                         start_fen=fen,history=moves[:t],fen=b.fen(en_passant='fen'),
                         source=[str(f),index,sha(game)])
                dest[phase].append(r)
                groups[s].append(r)
                break
        print(folder,list(map(len,primary.values())),list(map(len,extra.values())))
        if min(map(len,primary.values()))+min(map(len,extra.values()))>=6666:
            break
    roots = []
    for cohort in (primary,extra):
        for g in cohort.values():
            rng.shuffle(g)
        for batch in zip(*cohort.values()):
            if len(roots)>=19998:
                break
            roots.extend(rng.sample(batch,3))
    for r in roots:
        r['group'] = sha(key(r['start_fen']).encode())
    require(len({key(r['fen']) for r in roots})==len(roots),'duplicate')
    receipt.update(extend_seed=SEED,book=sha((Path.home()/'Tune/open-moves/open-moves-unique.fen').read_bytes()))
    (out/'provenance.json').write_bytes(encode(receipt))
    (out/'roots.jsonl').write_bytes(b''.join(encode(r)+b'\n' for r in roots))
    print(len(roots),Counter(r['cohort'] for r in roots))


if __name__=='__main__':
    select(Path(sys.argv[1]))
