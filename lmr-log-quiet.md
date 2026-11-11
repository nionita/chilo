# Logarithmic quiet-move LMR experiment

Branch: `lmr-log-quiet`, based on the current NMP tools, with legacy NMP
and RFP off. Legacy LMR remains the default; this experiment changes no
normal engine defaults. No cloud match has been launched.

## Frozen first comparison

Both players: spsa150b futility `[0,40,158,488,754]` at depths 1–5,
RFP disabled, legacy NMP, explicit frozen g4t4 network. Match-mode margin
arrays start at depth 1: the leading zero is intentional.
`lmr_scheme` selects `legacy` or `log_quiet` per player in
`SearchParameters` and the match JSON. Omission means `legacy`.

Use `scripts/selfplay_match_lmr.example.json` as the starting configuration.
It proposes the previous screen budget (120k nodes/move, 1,500 paired openings),
not an authorization to launch a match. Check artifact paths/hashes and freeze
an executable, net, book, config and source receipt before cloud work. Use a
fresh run directory; never resume a historical match with a changed executable.
The effective match contract records each player's LMR scheme and rejects a
changed selection on resume. The default build retains legacy NMP; do not
compile this comparison with `CHILO_NMP_GATED_DYNAMIC=1`.

## Exact log_quiet rules

At each ordered legal-move list, `w` starts at zero for the first quiet move.
Quiet means no capture or promotion, including castling. All quiet moves
advance the counter, including passed-pawn moves, checks, and moves skipped
by ordinary futility. Captures and promotions do not advance it.

The integer table in `search_lmr.h` stores
`r = round(5.5 * ln(1 + w/25))`, rounding positive halves upward. The normal
child depth is `d = parentDepth - 1`; reduced child depth is `max(1, d-r)`.
There is no logarithm or floating-point computation in search.

Do not reduce at root, in PV nodes, at parent depth <= 2, on the first
ordered legal move, on captures/promotions, on passed-pawn moves, or on
moves giving check. Passed status is measured in the parent position:
no enemy pawn ahead on the same or adjacent files, without a rank threshold.
Quiet check evasions may be reduced, except the first legal move. The
zero-based quiet index and the legal-move index are separate counters.

A reduced null-window search that beats alpha is re-searched at full child
depth, as in legacy LMR. Existing PVS full-window re-search remains unchanged.
Per-move match journals record reduction, re-search and in-check reduction
counts for both players, alongside nodes and completed depth.

## Variations to retain for later

The first experiment allows reductions while in check and exempts moves that
give check. Later, separately scoped variants may exempt check evasions or
allow quiet checking moves to be reduced. Rounding and formula coefficients
are also frozen for the first comparison. Do not mix these variants' labels.

## Earlier experiments and interpretation

`d20638f` (`lmr-sf-like-depth-check`) used a different depth-dependent step
table and a quiet counter. `fc21ef9` separately changed quiet-history updates.
Neither change is imported here. Legacy LMR retains its original legal-move
index and check exclusions; only the new scheme uses the quiet counter.

Fixed-node match outcomes screen behaviour under equal node budgets. They do
not establish timed playing strength or remove the need for a later timed
SPRT. Retain complete paired-game evidence and the frozen measurement contract.

## Local validation

Release and `CHESS_VALIDATE_STATE` engine regression suites passed, including
all 256 precomputed rounding entries, eligibility/depth-floor/passed-pawn
checks, real log-scheme search, legacy default/explicit agreement across
isolated contexts, and position/hash restoration. C++ match statistics,
context and referee tests passed; all 21 Python match tests passed, including
per-player LMR selection, invalid settings and changed-scheme resume refusal.
Validation perft: start position depth 4 = 197281; Kiwipete depth 3 = 97862.
These short synthetic tests are implementation checks, not strength evidence.
