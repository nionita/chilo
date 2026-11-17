# KRK transition comparison, 2026-11-17

Replayed the saved capture-to-KRK fixture from the Syzygy integration, plus its
color reversal and both sides to move. Same f345654 AVX2 executable, frozen g4t4,
120000 nodes per search, one sequential worker, fresh process per search.
LMR log_quiet; remaining pruning defaults. Only SyzygyPath changes between sides.
This is a bounded search diagnostic, not a game-strength test or mating test.

| Position | WDL disabled | WDL enabled |
|---|---|---|
| White rook, strong side to move | Rxa8, +296 cp | Rxa8, +28000 TB score |
| Black rook, strong side to move | Rxa1, +322 cp | Rxa1, +28000 TB score |
| Black knight, weak side to move | Nc7, -22 cp | Nc7, -24 cp |
| White knight, weak side to move | Nb3, -28 cp | Nc2, -24 cp |

Scores are from the side to move. 28000 is an artificial known-win search bound,
not a learned 280-pawn evaluation or evidence of improved mating technique.
Both enabled strong-side captures produce verified three-piece WDL hits.

The stored fixture was originally a mechanism test. It was never established as
a position where the net-only engine declined simplification, and these results
do not reproduce that failure. The original GUI pre-trade positions were not
provided in the conversation. A behavioral correction needs a failing position
where the disabled engine chooses the bad trade and enabled search avoids it,
or the reverse for a beneficial simplification.

results.json pins source, executable/net hashes, FENs, settings and completed
iteration diagnostics; logs retain full UCI output. The driver uses the same
local table directory and verifies the g4t4 hash before running.
