# Stalemate at the quiescence horizon

The fixture `k7/8/2K5/1Q6/8/8/6PP/8 w - - 0 1` has five pieces.
Forcing `Qb6` leaves Black with no legal move and no check. The unfixed
engine gave White +1371 cp at depth 1 and 0 at depth 2. At depth 1 the
child was evaluated by quiescence, which could return stand pat or a
cached bound without recognizing stalemate.

The fix checks for a legal move before returning a stand-pat cutoff or
horizon TT cutoff, and when no tactical move was generated. This keeps
ordinary quiet positions eligible for stand pat. A stalemate returns
zero and retains a terminal leaf. Checkmate continues to use its
mate-distance score.

The regression failed before the fix. It passed after the fix in release
and state-validation builds, including with Syzygy fixture tables enabled.
It covers the forced move at both depths, a full window, fail-high and
fail-low scout windows, and a horizon TT cutoff. State-validating engine
tests passed. Perft returned 197,281 at start-position depth 4 and 97,862
at Kiwipete depth 3.

## Matched game replay

The control was the frozen `Chilo-nofut-5bc25d0` executable from the
stopped 1,800-game depth-2 Barbarossa match. The candidate used the same
embedded g4t4, 64 MiB Hash, four-piece Syzygy, and futility/RFP disabled
(`CHILO_FUTILITY_MAX_DEPTH=0`, `CHILO_RFP_ENABLED=0`). The relevant
engine sources on `develop` matched `5bc25d0` before the fix. Each replay
searched the actual PGN position at every Chilo turn and retained TT and
heuristic state within that game. Both builds replayed the same move
prefixes. The control reproduced every recorded Chilo move.

Seed `2026112402` selected 16 Chilo losses per color from 32 distinct
opening pairs. The separate controls are all nine games that ended in
actual stalemate. They are useful for showing the bug's behavior near
stalemate and are selected for that outcome.

| Sample | Games | Chilo turns | Changed depth-2 move | Changed depth-2 score | Changed depth-2 node count |
|---|---:|---:|---:|---:|---:|
| Losses | 32 | 1,419 | 6 | 8 | 46 |
| Stalemate controls | 9 | 630 | 16 | 22 | 38 |

Five changed moves in the loss sample were on turns 51–80 in rounds
464 and 484. The remaining move was on turn 71 in round 629. Total
reported depth-2 nodes rose from 389,487 to 389,597 over the loss sample.
Matching node counts would leave open the cost of the extra legality
work per node. This replay did not measure timed strength or speed.

All six move changes reproduced when replaying each position in a fresh
process with its full game history. Stockfish 16 independently searched
the child after each candidate move at 200k and 1M nodes. Four of the six
changes ranked better at both budgets, including three positions from
the same game. The remaining two were already forced losses in both
lines.

| Round | Game move | Fixed move | 1M-node reference, Chilo perspective |
|---|---|---|---|
| 464 | `51...Ra6+` | `51...Ra3` | mated in 7 → mated in 6 |
| 464 | `78...Kc2` | `78...Ke1` | mated in 3 → mated in 2 |
| 484 | `78.Rh3` | `78.Rxd4+` | −3557 → −599 cp |
| 484 | `79.Rg3` | `79.Rxe3+` | −3317 → 0 cp |
| 484 | `80.Rf3` | `80.Rxe3+` | mated in 22 → −491 cp |
| 629 | `71...Rd1+` | `71...Rxh6` | −52 → −5 cp |

The change corrected some decisions close to stalemate, including a
possible save in round 484. The sample gives little indication that this
specific bug accounted for the broad match deficit. The reference scores
are search estimates. The fixed continuation after a different choice was
not played in the original match.

## Reproduction

The replay script, source hashes, position histories, cold confirmations,
reference grades and test logs are in
`build/barbarossa-qs-stalemate-replay/` in this worktree. The candidate
uses the ordinary AVX2 build with the two compile-time settings above.

```bash
make -j 4 BUILD_DIR=build/stalemate-nofut \
  EXTRA_CPPFLAGS='-DCHILO_FUTILITY_MAX_DEPTH=0 -DCHILO_RFP_ENABLED=0' \
  build/stalemate-nofut/release-avx2/chilo
out=build/barbarossa-qs-stalemate-replay
/home/nicu/Sources/chilo/.venv/bin/python "$out/replay.py" \
  "$out" build/stalemate-nofut/release-avx2/chilo
```
