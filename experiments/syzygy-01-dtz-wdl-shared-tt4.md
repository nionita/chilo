# Adopted four-piece tablebase policy

On 2026-11-21 the operator adopted root DTZ with interior WDL fallback
and shared transposition-table keys for tablebase-enabled play. The
tested source is `bda92930255e32ce79e6703e381cb5c24df8d26b`, tagged
`baseline/syzygy-01-dtz-wdl-shared-tt4`. Its implementation is on
`exp/syzygy-dtz-wdl-dirty` and is integrated into `develop`. The
adopted policy and four-piece limit apply by default once `SyzygyPath`
is configured. Archived executables reproduce the DTZ-only controls. The
[UCI cleanup record](uci-cleanup-and-barbarossa-20261122.md#uci-cleanup)
records the removal of the playing-policy selector from `develop`.

The tested binary is `~/Tune/Engines/chilo-syzygy-dtz-wdl-dirty-bda9293-avx2`,
SHA-256 `1363629daba963864fa7663c9f7e5fe8e9beb3eb824bf907ea8e6602d6530afb`.
It embeds g4t4 and uses the `search-02-pv-before` settings. The tested binary
used `SyzygySearchPolicy=root_dtz_wdl` and `SyzygyProbeLimit=4`, with
`SyzygyPath=/home/nicu/Tune/syzygy/3-5-piece` for the verified local tables.

At a fully ranked root, DTZ ranks the allowed moves and the engine searches
the admitted subset with ordinary NNUE. Otherwise, interior WDL can cut
within the configured eligibility rules. Both paths share ordinary TT keys
and retain warm entries when switching. Round 559 at `68...Re5+` remains a
verified case where WDL changed a drawing choice into a loss at a particular
node budget. At equal completed depth both variants drew in the replay. The
example establishes a budget-dependent choice and leaves the mechanism open.

## Acceptance evidence

Each match ran at 10+0.1 with two concurrent games, paired colors, the same
binary on both sides, and no adjudication. Frozen input hashes passed
verification.

| Openings | Control | Complete pairs | Score | Elo, 95% error |
|---|---|---:|---:|---:|
| Sparse endgames | Root DTZ | 1,679 | 50.30% | +2.07 ± 0.99 |
| Natural 8–14-piece starts | TB off | 1,000 | 51.50% | +10.43 ± 4.70 |
| Normal openings | TB off | 1,940 | 50.67% | +4.66 ± 8.28 |

The normal-opening match stopped at the scheduled morning cutoff. The
paired result agrees between the PGN and autosave and excludes one extra
game whose colors-swapped return game was incomplete. The confidence
interval is −3.62 to +12.94 Elo. The operator accepted this as a practical
check alongside the two focused book results. These measurements cover
four-piece tables at the tested time control.

The frozen receipts, PGNs, logs and autosaves are in these run directories
under `/home/nicu/Sources/chilo/build/`.

- `dtz3-endgames-timed-20261120/`
- `dtz3-transition-vs-off-20261120/`
- `dtz3-normal-vs-off-overnight-20261120/`
