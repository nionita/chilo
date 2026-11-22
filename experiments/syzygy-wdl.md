# Syzygy tablebase setup

The default playing policy uses root DTZ and interior WDL with shared TT
keys. The [adoption record](syzygy-01-dtz-wdl-shared-tt4.md) documents the
four-piece results. Fathom revision and license are retained in
`third_party/fathom/CHILO.md`.

## Configuration

UCI:

```text
setoption name SyzygyPath value /home/nicu/Tune/syzygy/3-5-piece
setoption name SyzygyProbeLimit value 4
```

The empty path or limit zero disables probing. Paths may contain spaces.
Configuration changes stop/join the UCI search and invalidate cached knowledge.
An invalid path disables probing and emits an error; missing individual material
classes fall back to search. `info` reports `tbhits`, `tbprobes`, `tbcutoffs`.
For a DTZ-only control, set `SyzygySearchPolicy` to `root_dtz`.

Training collection accepts `--syzygy-path DIR`, `--syzygy-probe-limit 0..5` and
`--syzygy-adjudicate`. Supplying a directory enables search probing; adjudication
is opt-in. The output CSV retains its existing columns and piece-count filter.
A new `OUTPUT.metadata.json` sidecar records settings, WDL identities, seed,
game/sample counts and termination counts. Existing CSV/metadata paths are refused.

Competitive match JSON accepts a shared optional object:

```json
"syzygy": {
  "path": "/home/nicu/Tune/syzygy/3-5-piece",
  "probe_limit": 4,
  "adjudicate": false
}
```

Relative paths resolve against the config directory. Adjudication requires enabled
tables. Invalid explicit selfplay configuration fails before games start. Enabled
match contracts include WDL and DTZ filenames, sizes, hashes and settings.
Adding, removing or changing a table file invalidates resume. Omission keeps the disabled contract
shape. Frozen historical executables and runs remain the recovery authority.

## Semantics and limits

Root DTZ uses the actual halfmove clock. A complete ranking admits the moves
in the best outcome class, keeping the shortest DTZ choices for wins.
If a root cannot be fully ranked, the engine searches with interior WDL.
Interior probes require zero halfmove clock, no castling rights, and material
within the probe limit and available collection. Missing probes continue search.
Five-valued WDL maps cursed wins/blessed losses to rule-50 draws. Wins/losses supply
numeric search bounds at +/-28000, below mate scores and above clamped static
evaluations. Actual mate, stalemate and repetition take precedence. Artificial
null-move subtrees do not probe. The adopted policy shares ordinary TT keys
between ranked roots and WDL fallback. Table configuration changes invalidate
contexts.

Adjudication probes actual played positions only. A successful eligible result
ends the game with `tablebase_adjudication` and the corresponding game-result label.
A search cutoff never becomes an ordinary training leaf, and synthetic TB scores
are not written as centipawn labels. Sparse leaf retention and dedicated TB training
targets remain separate future work: the default minimum five-piece filter is
still present. The training collector retains its WDL-only search and
adjudication path. Nonzero-clock positions are ineligible for WDL adjudication.

## Local playing tables

For local playing builds use `~/Tune/syzygy/3-5-piece`. This collection has
50 WDL and 38 DTZ files and a `SHA256SUMS` file. It includes partial
five-piece coverage. The adopted limit of four probes up to four total
pieces, including both kings. With a higher limit, positions of material
classes missing from the collection fall back to search.

## Original import and validation

The following records the initial three-piece import and tests. All ten
supplied files were copied from `/tmp/syzygy` to
`/home/nicu/Tune/syzygy/3-piece`, made read-only, and checked by SHA-256 against the
originals. `manifest.json` records the transfer. Hashes prove copy identity, not
an independent authenticity check against the table publisher.

Run `make syzygy-tests`; set `CHILO_SYZYGY_PATH` for another local collection.
The Python integration suite needs python-chess in `.venv`; without the supplied
three-piece collection those integration tests skip explicitly.

Validation: eight integration tests, including 500 deterministic legal three-piece
probes compared against python-chess, UCI configuration, adjudication in both
selfplay modes, terminal precedence, partial/missing tables, resume identity changes,
and CSV sentinel exclusion. C++ tests additionally cover capture into KQK, score
classification, clock-sensitive TT/context reuse, configuration invalidation,
full-state restoration and mate precedence at the fifty-move boundary.

State-validation engine suite (24 tests), start-position perft through depth four
(197281), referee/context/statistics tests, 22 existing selfplay process tests,
19 profile tests and five NMP tool tests passed. Linux scalar/AVX2 and Windows
scalar/AVX2 UCI/collector builds passed; Windows binaries were cross-compiled,
not executed. Four/five-piece missing-table fallback is tested, but exact probes
for those material sizes require additional tables.

Small single-worker diagnostics with frozen g4t4, original log_quiet LMR policies,
120000 nodes and no DTZ select the captures entering won KQK/KRK and report WDL
hits. Source default pruning settings apply; these are mechanism fixtures, not
profile strength or performance evidence. Logs and receipts live in
`experiments/evidence/syzygy-wdl-20261117/`.
