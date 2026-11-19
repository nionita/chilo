# Clock-aware Syzygy DTZ at the playing root

The experiment branches from `6343a4f`, the WDL root-filter framework
with ordinary NNUE TT reuse. Select `SyzygySearchPolicy=root_dtz` via UCI
with `SyzygyPath` configured and `SyzygyProbeLimit=4`. The default remains
`legacy`.

At a covered root, one serialized Fathom root probe supplies a complete
set of per-move clock-aware outcomes and distances. Chilo checks immediate
mate, stalemate, repetition and fifty-move outcomes against the actual
state before choosing an outcome class. It keeps only the shortest wins,
or all moves in the best draw or loss class. The ordinary NNUE search ranks
the surviving moves, using its usual TT keys and reuse. A filtered or
caller-restricted root cannot publish an unrestricted exact TT score.

Cursed wins and blessed losses count as draws. A quiet decisive line at
exactly clock plus distance 100 is ambiguous because bundled Fathom DTZ
can round by one. The experiment falls back to the caller's full move set
in that case, as it does for an incomplete ranking. Actual mate and zeroing
moves are exempt from the rounding check. Repetition uses the real history
to handle immediate draws. The table distances do not encode future
repetition history.

DTZ here is measured from the **root**, in plies to a zeroing move or mate.
A quiet move adds one ply to the child's distance. The replay uses the
historical AVX2 PV-before profile, g4t4, spsa150b, legacy NMP, RFP off and
four-piece probe coverage. The ledger includes the engine, network and
manifest hashes, plus the verified SHA-256 of all 88 WDL and DTZ files in
the combined directory.

| Replay | Result |
|---|---|
| Round 752, 480k nodes | `Rf6`, the only admitted win at the shortest distance of 10 plies. `Kd4` is a draw and was excluded. The reversed-color position chose `...Rf3`. |
| Round 1257, 480k nodes, clock 26 | `...Qd2+` is the only admitted shortest win at 13 plies. `...Qe2+` is also a win and takes 25 plies. The one-node fallback also chose `...Qd2+`. |
| Round 1257 board at clock 87 | The line at distance 13 hits the rounding boundary. All 26 moves remain allowed and the search matches ordinary NNUE. |
| Missing DTZ or uncovered five-piece position | The position falls back to ordinary NNUE, with identical deterministic iteration output and best move. |

Python-chess independently confirmed 70 move distances, including the
two main replays, their relevant color reversal, en passant, and all
promotions in the fixture. Queen and rook promotions that tied at distance
one were both admitted. The fixtures also cover the best drawing reply,
the full move set in a lost position, immediate threefold, stalemate, and
mate taking precedence at clock 100.

Release and state-validating search-entry tests passed with real tables.
They cover the caller restriction, all-root analysis, raw leaf collection,
early-stop fallback, board and history restoration, and warm TT safety.
The state-validating engine suite and perft passed, including 197,281 at
start-position depth four and 97,862 at Kiwipete depth three. The existing
WDL fixture suite still verifies 127 move ranks and matches the frozen
engine when the original root filter is off.

These are move-selection diagnostics. There is no conversion or playing
strength result for this policy.

## Reproduce

Build the AVX2 profile binary with the settings above. With python-chess
installed:

```sh
run="$HOME/Tune/futility/syzygy-wdl4-endgames-timed-20261118"
python experiments/evidence/syzygy-dtz-root/check.py \
  --engine build/dtz-root/release-avx2/chilo \
  --weights "$run/weights.bin" --tables "$HOME/Tune/syzygy/3-5-piece"
CHILO_SYZYGY_PATH="$HOME/Tune/syzygy/3-5-piece" make search-entry-tests
```
