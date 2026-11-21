# Explicit search entry order

Implemented on `exp/search-entry-order`, created from `develop` at `f4374cc`
and fast-forwarded through the committed Syzygy/damping work at `abbe5c7`.
The damping experiment branch and all frozen conversion evidence remain intact.
This follow-up is not merged into `develop` and adopts no playing profile.

Recursive alpha-beta and quiescence now enter in this order:

1. Fifty-move counter, then repetition, unless inside an artificial null subtree.
2. Stop handling, retaining the existing raw nonterminal leaf payload.
3. Syzygy eligibility and probing, including terminal-position protection.
4. TT cutoffs, search pruning and NNUE evaluation.

A shared private helper returns rule-draw scores and terminal leaf payloads
without NNUE inference. For a potential rule draw while in check, it generates
legal moves to give checkmate precedence; otherwise no move generation is
needed for the rule check. Mate-distance scoring is preserved. Rule draws are
handled independently of Syzygy and no longer reside in its wrapper.

At the alpha-beta horizon, quiescence owns the entry checks so they run once.
The existing non-PV horizon TT cutoff is retained after TB processing, with
any TB bounds applied and no invented evaluation payload. Normal quiescence
recursion does not gain TT probing.

Every quiescence move now pushes/restores position history, including quiet
check evasions. Captures, pawn moves/promotions and lost castling rights set
the existing irreversible boundary. Normal returns, beta cutoffs and stopped
searches restore board and history before returning. The recursive twofold
cycle shortcut is unchanged; quiescence can now use it consistently. Artificial
null subtrees suppress rule-draw checks and TB probes through their whole
subtree; their existing synthetic clock updates are unchanged.

The root checks the fifty-move boundary and actual threefold repetition before
initializing NNUE. A terminal root returns `completed=true`, score zero (or a
mate score when appropriate), `hasMove=false`, depth/nodes/PV length zero and
no evaluation/sample/root-move payload. UCI emits `bestmove 0000`. A second
root occurrence remains searchable. A bare FEN supplies no repetition history;
UCI move history and caller-owned contexts keep their existing ownership.
The competitive referee still uses three occurrences. Training collector
adjudication/filtering, raw inference and optional damping are unchanged.
No public API or configuration fields were added.

## Verification

`make search-entry-tests` builds and runs release and state-validating tests.
The dedicated translation unit includes search with external-work spies,
without production instrumentation or new public hooks. It verifies:

- Rule draws precede NNUE inference, TB eligibility/probes and cached TT
  cutoffs, including stopped entries and alpha-beta horizon dispatch.
- Checkmate/escapable-check behavior at clock 100 in both recursive paths and
  the root; terminal root checks also bypass NNUE initialization.
- Quiet QS evasions reach repeated children; captures/promotions reset history;
  ordinary, cutoff and interrupted paths restore all history indices.
- Artificial null clock/history cannot establish draws, and null subtrees do
  not probe TB; ordinary TB and horizon TT controls verify the spies execute.
- Recursive twofold and root threefold behavior remain distinct.

The UCI regression in `scripts/test_search_entry.py` checks real reversible
knight histories, twofold/threefold roots, bare-FEN history reset, fifty-move
roots and `ucinewgame`.

Full validation: release/state-restoration engine suites, state-validating
start-position perft 4 = 197,281 and Kiwipete perft 3 = 97,862, real three-piece
WDL integration, UCI/collector/selfplay/profile/fastchess checks, and Linux
and Windows scalar/AVX2 UCI/collector builds. Windows binaries are cross-built,
not executed on this host. No experimental match or conversion replay is run.

All checks above passed on 2026-11-17: 69 targeted Python tests, the dedicated
release/validate entry suites, both engine suites, perft, and C++ match/context/
referee tests plus 23 selfplay Python tests. The existing 704-ply context test
now expects a terminal root and also checks recovery after an irreversible
pawn reset, retaining its history-growth coverage. Validation logs are retained
locally under `build/search-entry-order-validation/`.
