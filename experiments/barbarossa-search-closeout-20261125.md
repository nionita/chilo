# Barbarossa search investigation closeout

The branch table is the closeout snapshot. The subsequent operator decision
and integration are recorded in
[the adoption note](barbarossa-search-adoption-20261125.md).

The investigation used frozen g4t4 Chilo builds and Barbarossa 0.9.0-r90e.
The goal was to identify actual playing mistakes and distinguish search,
evaluation and rules issues. The results support carrying forward engine
correctness fixes and keeping the measured search options available for
follow-up. They establish no new default strength profile.

## What was learned

- The UCI simplification and 64 MiB runtime hash match was recorded in
  [the cleanup notes](uci-cleanup-and-barbarossa-20261122.md). The old
  400-game 60+1 result was 37.38%, −89.67 ± 27.52 Elo.
- The depth-1 and depth-2 score probes measured shallow search scores
  that included QS. They did not settle which standalone evaluator was
  stronger. The independent positions, reference grades and controls
  remain available for checking individual disagreements.
- Depth-2 tracing identified real QS stalemate, SEE recapture-legality,
  and checked-QS issues. A separate repetition change requires a third
  occurrence when the first was at or before the root. The later en
  passant hash fix already reached develop. It makes the hash ignore
  targets that confer no legal capture and resolves both reported
  threefold warnings.
- The 400-game depth-2 combined build scored 48.00%, −13.90 ± 32.02 Elo,
  compared with 28.12% for the prior SEE/QS-corrected control on the same
  openings. The combined build enabled frontier QS checks and check
  extensions and included the repetition change. Futility and RFP were
  off. The match measured the bundle.
- On the fresh 20-pair 60+1 book, the combined build with the en passant
  fix scored 16.25% without FP/RFP. FP alone raised it to 35.00%. FP plus
  RFP also scored 35.00%. The paired FP change was +18.75 percentage
  points (95% interval +2.50 to +32.50); RFP's interval was −16.25 to
  +16.25. The earlier 400-game timed match used different openings.
- At depth 6 with FP and RFP on, Chilo scored 46.88%, −21.74 ± 32.88 Elo
  over 400 games. Median Chilo work was 16,204 nodes, with 65.4% of
  searches at or under 24,000 nodes. Median Chilo/Barbarossa reported
  work on identical starts was 1.83× with both checking options on and
  1.47× with both off. This is a fixed-depth search-cost diagnostic.
- First-move non-PV cutoffs ran at 92.42% in depth-6 opening replays and
  92.09% in the depth-12 opening iteration. Excluding cutoffs by the
  TT move gave 90.08% in the depth-12 sample. In timed round 9, the decisive
  SEE-negative sacrifice was ordered 34th and already searched at full
  local depth. One further completed root ply found it in the same
  slot. The other verified timed losses illustrated a queen fork and
  a quiet rook defense against a passed pawn.

## Branch retention

| Local branch | Audited tip | Retention decision |
|---|---|---|
| `develop` | `0ccb33b` before this closeout | Keep. It contains the UCI cleanup and legal en passant hashing. |
| `exp/qs-stalemate` | `0789b41` | Keep the correctness code for focused integration. The existing `evidence/qs-correctness-20261124` tag makes the branch pointer redundant once its work is integrated. |
| `exp/repetition-scope` | `de8202c` | Keep the search repetition rule as a separate integration candidate. The combined evidence tag preserves it. The branch pointer can retire after porting. |
| `exp/frontier-checks` | `958e9ef` | Preserve the independently selectable options for eventual testing. The standalone branch pointer is redundant after tagging the combined evidence. |
| `exp/barbarossa-depth2-allfix` | `247a333` | Retire the temporary combined branch pointer. It is an ancestor of the combined evidence tag. |
| `exp/barbarossa-timed-pruning` | `52a4bb1` | Retire the branch pointer when the combined setup is no longer needed for immediate testing. The tag preserves the exact source and reports. |
| `exp/barbarossa-tactical-replay` | `6f47ac3` | Retire the branch pointer after archival. Its separate tag preserves shallow scores, pilot, and reply-trace tooling. |
| `exp/barbarossa-depth2-tree` | `856bcb3` | Retire the branch pointer after archival. Its separate tag preserves full-tree tracing and local interventions. |
| `exp/legal-en-passant-hash`, `exp/uci-option-cleanup` | `0ccb33b`, `5bc25d0` | Both pointers are redundant because their tips are reachable from develop. |
| `exp/lmr-depth-scaling` | `06fbd7f` | Keep the independently scoped experiment. The completed 0.40/10 test was inconclusive at −5.21 ± 23.87 Elo. The separately reported remaining-depth test was still interim at the last discussion. |
| `exp/g5-training-data`, `build/win-simp` | `d4ca76f`, `8f1eed1` | Keep outside this closeout. G5 is separate collector work and the Windows branch contains the unique 0.8.0-simp identity. |

Retiring a pointer can be done after releasing its worktree. Inspect the
worktree and its ignored outputs first. This closeout preserved evidence and
left the source branches and worktrees in place. Preserve the frozen match
directories for the original PGNs, binaries, receipts, logs and autosaves.

## Evidence

- `evidence/barbarossa-tactical-replay-20261125` points at `6f47ac3`.
- `evidence/barbarossa-depth2-tree-20261125` points at `856bcb3`.
- `evidence/barbarossa-search-investigation-20261125` points at `52a4bb1`
  and reaches the combined, frontier, repetition and QS histories. On this
  tag, see `experiments/barbarossa-depth2-allfix.md`,
  `experiments/barbarossa-timed-pruning.md`, `experiments/barbarossa-depth6.md`
  and `experiments/barbarossa-timed-losses-20261125.md`.
- Frozen games and later tactical traces remain under
  `~/fastchess/matches/chilo-allfix-pruning-vs-barbarossa-60plus1-20pairs-20261124`,
  `~/fastchess/matches/chilo-allfix-pruning-vs-barbarossa-depth6-200pairs-20261124`
  and `~/fastchess/matches/chilo-allfix-vs-barbarossa-depth2-200pairs-20261124`.
- The older replay and trace worktree outputs used above are archived under
  the timed-series directory in
  `analysis/barbarossa-replay-evidence-20261125.tgz`. The archive includes
  a manifest of its members and their hashes.
- The reusable procedure and tools are in
  [the gameplay investigation skill](../skills/chilo-gameplay-investigation/SKILL.md).

## Next investigation

Take a fresh timed-loss sample with matched quiet controls. Screen both
engines' score changes, then grade the alternatives and actual replies at
two independent budgets. Stratify confirmed mistakes into late tactical
replies, quiet defenses, repetition and endgame conversion. Trace each at
its original budget and at the next completed depth. For LMR in particular,
sample reduced quiet scouts that failed low and re-search them at full
depth with the same window and history. Use the proportion that cross
alpha to identify specific late moves or positions for a targeted change.
Keep familiar examples such as round 9 as regression cases and use new
games to estimate how common the pattern is.
