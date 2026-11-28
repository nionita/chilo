# Search experiment: 16-byte transposition table

## Implementation

The experiment branches from `develop` at `e14e9e85` with the
`search-03-checking` defaults. The compact build uses the same full key, move,
score, depth and bound fields with a 16-bit generation field. The default
24 MiB Hash holds 1,572,864 compact entries versus 1,048,576 control entries.
The compact build uses modulo indexing at 24 MiB and mask indexing at 64 MiB.

The ordinary counter advances once per search that observes a different
latest irreversible move in its recorded game history. The position key after
that move identifies it across UCI history replays and reversible replies. The
engine counts pawn moves, captures and losses of castling rights as
irreversible. A historyless root supplies no aging event.

The high generation bit identifies isolated searches. Each namespace has a
15-bit counter and clears its own entries before reusing generation zero.
Isolated searches advance their counter per invocation. Ordinary searches can
probe older ordinary entries, with the generation used for collision
replacement.

Develop uses the 16-byte layout and irreversible-move aging after integration.
The 24-byte control remains available in the frozen match directories and in
experiment commit `c054adc`.

## Historical verification

The experiment built both Linux release binaries in separate output directories using
`make chilo` and
`make BUILD_DIR=build/tt-control EXTRA_CPPFLAGS=-DCHILO_TT_COMPACT=0 chilo`.
Both verification builds used GCC 13.3.0 and the embedded g4t4-64x8 export
from `generated/generated_nnue_manifest.json`.

| Layout | Executable | SHA-256 |
|---|---|---|
| 16 bytes | `build/release/chilo` | `9fb750c6e863c069e58f41d905c72466c6ff04a75705b3b925ff9315f32b72ba` |
| 24 bytes | `build/tt-control/release/chilo` | `b542a54256e2d6ec9f287d19dd3885c0b7885c1caedc0b10179d149289132ea1` |

Both layouts passed the release engine regressions, release and state-validation
search-entry tests with local four-piece Syzygy fixtures, and UCI searches at
24, 64 and 33 MiB. The compact layout also passed the full state-validation
engine suite and the self-play regression suite, including 23 process tests.
Start-position state-validation perft returned 197,281 at depth 4.

## Timed smoke and overnight match

The 24 MiB smoke finished 3 wins, 3 losses and 2 draws for TT16. The 1 MiB
overnight match finished 148 wins, 140 losses and 212 draws in 500 games at
60+1. TT16 scored 50.8%, or +5.56 ±23.06 Elo. That result is inconclusive.

## TT probe diagnostics

UCI emits cumulative `ttprobes` and `tthits` for alpha-beta and QS combined,
with `qttprobes` and `qtthits` for the QS subset. An accepted matching entry
counts as a hit before depth and bound checks. The fixed-depth tools retain
these fields in their output.

Four openings from the 24 MiB smoke were searched to depth 11, with a fresh
process per position and the same embedded network in both layouts. Rates are
computed from the sum of hits divided by the sum of probes.

| Hash | Entry | Total probes | Total hits | Total hit rate | Alpha-beta hit rate | QS hit rate |
|---|---|---:|---:|---:|---:|---:|
| 1 MiB | 24 bytes | 3,518,976 | 317,351 | 9.02% | 20.54% | 1.16% |
| 1 MiB | 16 bytes | 3,530,343 | 370,019 | 10.48% | 23.73% | 1.30% |
| 24 MiB | 24 bytes | 3,842,320 | 589,588 | 15.34% | 33.40% | 1.88% |
| 24 MiB | 16 bytes | 2,962,579 | 470,817 | 15.89% | 34.64% | 1.86% |

Per-position results, engine hashes and search contracts are in
`build/tt-probe-diagnostics-20261128/` in the experiment worktree. The
sample starts from cold tables and measures key matches rather than direct
score cutoffs or between-move reuse.
