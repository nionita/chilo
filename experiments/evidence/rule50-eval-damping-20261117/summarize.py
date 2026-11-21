"""Independently replay each journal and annotate the bounded comparison."""
import hashlib
import json
from pathlib import Path
import chess
import chess.pgn
import chess.syzygy

p = Path(__file__).resolve().parent
cases = json.loads((p / 'cases.json').read_text())
rows, pgns = [], []
with chess.syzygy.open_tablebase('/home/nicu/Tune/syzygy/3-piece') as tb:
    for label in ('off', 'on'):
        for line in (p / f'{label}-games.jsonl').read_text().splitlines():
            entry = json.loads(line)
            g = entry['game']
            canonical = json.dumps(g, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
            assert hashlib.sha256(canonical.encode()).hexdigest() == entry['sha256']
            c = cases[g['opening_index']]
            b = chess.Board(g['fen'])
            strong = c['strong_color'] == 'white'
            pg = chess.pgn.Game()
            pg.setup(b)
            pg.headers['Event'] = f"Rule50 damping {label}: {c['material']} {c['name']}"
            pg.headers['White'] = pg.headers['Black'] = 'g4t4 damping ' + label
            node, strongmoves, first_loss = pg, 0, None
            for ply, m in enumerate(g['moves'], 1):
                move = chess.Move.from_uci(m['uci'])
                assert move in b.legal_moves
                strongmoves += b.turn == strong
                node = node.add_variation(move)
                node.comment = f"score_stm={m['score']} depth={m['depth']} nodes={m['nodes']} tb_hits={m['tb_hits']}"
                b.push(move)
                wdl = tb.probe_wdl(b) * (1 if b.turn == strong else -1)
                if wdl != 2 and first_loss is None:
                    first_loss = {'ply': ply, 'wdl_strong_side_reset_clock': wdl, 'fen': b.fen()}
            expected = {'checkmate': b.is_checkmate, 'fifty_move': b.is_fifty_moves,
                        'insufficient_material': b.is_insufficient_material,
                        'threefold_repetition': lambda: b.is_repetition(3),
                        'stalemate': b.is_stalemate, 'maxmoves': lambda: len(g['moves']) >= 200}
            assert g['reason'] in expected and expected[g['reason']](), (label, g['index'], g['reason'], b.fen())
            won = b.is_checkmate() and b.turn != strong
            pg.headers['Result'] = ('1-0' if strong else '0-1') if won else '1/2-1/2'
            pg.headers['Termination'] = g['reason']
            pgns.append(str(pg))
            rows.append({'damping': label, 'material': c['material'], 'case': c['name'],
                         'game': g['index'] + 1, 'reason': g['reason'], 'strong_won': won,
                         'strong_moves': strongmoves, 'plies': len(g['moves']),
                         'tb_hits': sum(m['tb_hits'] for m in g['moves']),
                         'first_loss_of_reset_clock_win': first_loss})
(p / 'summary.json').write_text(json.dumps(rows, indent=2) + '\n')
(p / 'games.pgn').write_text('\n\n'.join(pgns) + '\n')
for label in ('off', 'on'):
    for material in ('KBBK', 'KBNK'):
        distinct = [r for r in rows if r['damping'] == label and r['material'] == material and r['game'] % 2 == 1]
        print(label, material, sum(r['strong_won'] for r in distinct), '/', len(distinct))
