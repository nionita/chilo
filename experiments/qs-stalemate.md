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

## Follow-up SEE and checked-node audit

The QS fast predicate agreed with full SEE on the audited captures. Both
original paths could count illegal recaptures by absolutely pinned pieces.
For example, in `4k3/4n3/8/5p2/8/8/2B5/K3R3 w - - 0 1`, SEE returned
−230 for `Bxf5` because it counted `...Nxf5`. The knight on e7 cannot
leave the e-file. An independent exchange calculation that enumerates
legal recaptures returns +100. The corrected SEE checks whether each
recapture leaves its own king safe.

The differential used 2,926 legal captures across the 2,049 positions in
the earlier Barbarossa replay and the synthetic knight-pin fixture. The
original SEE sign disagreed with the legal-exchange calculation three
times. All three were falsely negative, including two game positions.
The corrected SEE sign agreed throughout this corpus. The direct
regression covers all three pins. A deterministic legal-game test also
compares the fast predicate with the full SEE sign for both colors.

Checked QS already guarded stand pat, SEE pruning and delta pruning.
The horizon TT and tablebase entry cutoffs could still return before
searching an evasion. Checked QS now enters the evasion search directly.
Ordinary beta cutoffs can happen after an evasion has been searched.
Checkmate, repetition, the fifty-move rule and interruption retain their
dedicated handling. An interrupted checked node no longer returns a
static score or publishes a leaf.

The checked-node test observes the moves actually made at the checked
position. Under a fail-low scout window it requires the full set of legal
evasions, including a negative-SEE capture and a quiet block. It also
covers a seeded horizon TT entry, a tablebase shortcut, a beta cutoff
after a searched evasion, checkmate and cancellation. The early TT return
and pinned knight both reproduced as regression failures before their
respective fixes.

Release and state-validating search-entry and engine tests passed with
the Syzygy fixtures. State-validating perft still returned 197,281 at
start-position depth 4 and 97,862 at Kiwipete depth 3. The delta margin
is 200 and the requested margin audit was conditional on finding no bug.
This audit verified the in-check delta bypass. It did not retune or
measure the margin outside check.

The corpus, audit source, before/after output and validation logs are in
`build/barbarossa-qs-audit/`.

## Depth-2 recheck after the SEE and checked-QS fixes

The recheck used `a52cc22`. It repeated the same 32 losses and nine
stalemate controls with futility and RFP disabled. The frozen control
returned identical scores, PVs and node counts on all 2,049 positions.
The fixed build changed 12 moves in the loss sample relative to the
frozen engine, up from six with the stalemate fix alone.

Compared directly with the stalemate-only build, the two additional
fixes changed six moves and seven scores in the 1,419 loss positions.
The six moves came from five different games and all reproduced with
fresh state and the same PGN history. They changed one more move and no
scores in the 630 stalemate-control positions.

| Round | Stalemate fix only | With both additional fixes | 1M-node Stockfish score, Chilo perspective | First build with new choice |
|---|---|---|---|---|
| 32 | `46...Qf5` | `46...Qf6` | mated in 1 → mated in 1 | SEE |
| 171 | `30.Ra3` | `30.f5` | −459 → +344 cp | SEE |
| 419 | `10...f5` | `10...Re4` | −199 → 0 cp | SEE |
| 484 | `83.Rf5` | `83.Rd4` | mated in 8 → mated in 7 | Checked QS |
| 484 | `90.Kf6` | `90.Kxg7` | mated in 2 → mated in 7 | Checked QS |
| 893 | `41...Bf4` | `41...Kg5` | mated in 3 → mated in 3 | SEE |

Stockfish 16 searched the child after both moves at 200k and 1M nodes.
The two early improvements held at both budgets. The other four were
forced losses at 1M under both choices. The SEE-only attribution uses
the separate `6c0ac27` checkpoint at the six changed roots with fresh
search state. No games were played from the alternate continuations.

The original 100-position score experiment used the default futility
setting. For that recheck the new Chilo build used the same setting,
hash and disabled tablebases. The stored Barbarossa and Stockfish scores
were reused. Chilo changed one move and one score, both in round 25
(`68...Kg5` → `68...Kf7`, −685 → −598 cp from White's perspective).
Its rank correlation with Stockfish on the same 96 positions went from
0.89319 to 0.89327. Barbarossa's remained 0.84329.

The replay data, paired score comparison, cold confirmations and reference
grades are in `build/barbarossa-qs-depth2-recheck/` in this worktree.
They measure search decisions on saved positions. Playing strength and
timing remain unmeasured for these corrections.
