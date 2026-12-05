# Estimating piece values on the g4t4 scale

These tools measure the score effects of removing material from positions in
saved games. Start from the search-06 developed baseline at `7b69448`.
Compare the inferred shared piece values with `develop` and the earlier
`exp/see350-no-delta` values during held-out search replay.

## Prepare a sample and measure it

Use the repository Python environment with `requirements-nmp.txt` installed.
Use explicit, completed PGNs and the verified g4t4 weights. Repeat `--pgn` to
mix sources. From the experiment checkout, with `PYTHON`, `GAMES_PGN` and
`G4T4_WEIGHTS` set to the Python executable and input paths, run

```bash
make eval_fen
"$PYTHON" scripts/sample_piece_value_roots.py \
  --pgn "$GAMES_PGN" --output-dir build/piece-value-study/roots
"$PYTHON" scripts/measure_nnue_piece_values.py \
  --sample-dir build/piece-value-study/roots --eval-fen build/release/eval_fen \
  --weights "$G4T4_WEIGHTS" --output-dir build/piece-value-study/measured
```

The sampler defaults to 20,000 development roots and 4,000 held-out roots.
The opening-based split can give a different game ratio than 80/20 on small
or concentrated corpora. Each game contributes at most five roots. Sampling
balances the three phase buckets when available, using 1 per minor, 2 per
rook and 4 per queen across both sides. Opening starts at 18, middlegame at
7, and all lower values are endgames. A quiet development root has a
non-checking, non-capturing, non-promoting played move and is outside check.
The source corpus and selection rule determine which positions the estimates
describe. The sampler reports how many positions it could fill.

Each removal or trade keeps the original side to move. A positive measured
delta means the side losing the left-hand bundle also lost eval. The raw
rows record the removed squares, variant FEN and both scores. The summary
reports medians, quartiles and whole-game bootstrap intervals. The
`near_saturation` count flags observations with either score at least 1390
points from zero. The candidate uses the pooled near-equal single-removal
medians, with at least 100 observations and 20 games per piece. The trade
rows show the observed delta alongside the delta each table implies.

## Step 3 inputs

Use the native-unit tables and ordering-range checks in
`measured/summary.json` with `roots/heldout.jsonl`. Replay from each row's
`start_fen` and `history`, then confirm the root FEN and use the recorded
played move as context. The manifest pins the held-out file, evaluator and
weights by SHA-256. The summary flags a candidate that would disagree with
SEE's current least-valuable-attacker piece-type order. Review such cases
during replay alongside moves crossing the zero SEE threshold and checks
gaining or losing an extension.

The adopted delta gains and +500 margin, futility settings, and null-move
settings remain fixed for that comparison.

## First smoke test

The 60+1 TT24 vs TT16 PGN from
`chilo-tt16-vs-tt24-60plus1-1mib-250pairs-20261127` supplied 90 development
and 40 held-out roots. g4t4 produced 632 single removals and 453 balanced-trade
measurements. All 40 held-out histories replayed to the saved FEN. The smoke
sample was below the coverage threshold for estimating a candidate table.

## Timed screening builds

Use the same shared value table for SEE, capture ordering, promotion gains
and the check-extension SEE gate. Select it at build time with
`CHILO_PIECE_VALUE_PROFILE`. Columns are pawn, knight, bishop, rook and queen.

| Profile | Value setting | Executable identifier |
| --- | --- | --- |
| 0 | 100 / 330 / 330 / 500 / 900 | `pv0` |
| 1 | 185 / 735 / 784 / 1010 / 1497 | `pvn` |
| 2 | 185 / 760 / 760 / 1010 / 1497 | `pve` |

Profile 2 rounds the knight and bishop midpoint, 759.5, to 760. Both
experimental profiles retain the provisional queen estimate. Use explicit
g4t4 weights and the same search settings for all three builds.

Proposed short-control screen at 10+0.1 uses 250 color-swapped opening pairs
per comparison with two concurrent single-thread games. Run `pvn` vs `pv0`,
`pve` vs `pv0` and `pvn` vs `pve` sequentially on a common randomized
opening sample. The four comparable local runs averaged about 28.5 seconds
per game. That projects approximately 1 hour 59 minutes per comparison and
5 hours 56 minutes total before turnover overhead.

## Adoption

On 2026-12-05 the operator adopted pve as the default on `develop` and
closed the experiment. [search-07-pve](profiles/search-07-pve.json) pins the
equal-minor table and the rest of search-06. The default table supplies SEE,
capture ordering, promotion gains and check-extension eligibility. The
calibrated g4t4 capture gains and +500 quiescence delta rule are inherited
from search-06. The tested implementation remains at
`evidence/nnue-piece-values-20261205` (`58f01aa`). New comparisons use
`baseline/search-07-pve`.

The equal-minor policy avoids an asymmetric SEE cutoff for a clean
bishop-for-knight trade. In the 4,000 held-out positions, pvn assigned
negative SEE to 236 captures previously at or above zero. Of those, 230
were bishop-takes-knight moves that went from 0 to −49. Queen removals from
near-equal positions often saturated the g4 nets, so the pve queen value
is the tested setting and remains provisional as a material estimate.

All timed matches used g4t4, 10+0.1, two concurrent single-thread games,
24 MiB hash, 50 ms time margin, tablebases off and no score adjudication.
The first three matches reused 250 openings. The follow-up selected 1,450
pairs from the full book with fastchess seed `1131557360`. It completed
2,900 games normally in 12:01:44.

| Match | Games | First engine score | Ordinary Elo, 95% margin |
| --- | ---: | ---: | ---: |
| [pvn vs pv0](/home/nicu/fastchess/matches/pvn-vs-pv0-10plus01-250pairs-20261204/launcher.log) | 500 | 50.80% | +5.56 ± 23.46 |
| [pve vs pv0](/home/nicu/fastchess/matches/pve-vs-pv0-10plus01-250pairs-20261204/launcher.log) | 500 | 49.00% | −6.95 ± 20.94 |
| [pvn vs pve](/home/nicu/fastchess/matches/pvn-vs-pve-10plus01-250pairs-20261204/launcher.log) | 500 | 48.30% | −11.82 ± 22.09 |
| [pve vs pv0, follow-up](/home/nicu/fastchess/matches/pve-vs-pv0-10plus01-1450pairs-20261204/launcher.log) | 2,900 | 50.81% | +5.63 ± 9.21 |

Across both pve–pv0 matches, pve scored 50.54% over 3,400 games. The pooled
estimate was +3.78 Elo, with a 95% opening-paired bootstrap interval of
−4.80 to +12.17. The bootstrap groups the 12 openings shared between runs.
The short-control evidence is compatible with a small regression or a gain.
Adoption is the operator's baseline choice.

Match receipts, PGNs, autosaves, and frozen engines remain in their run
directories. The local worktree artifacts were copied and byte-compared
before retirement. The
[retained study](/home/nicu/Sources/chilo/build/chilo-piece-values-evidence-20261205/piece-value-study-20261204)
includes the frozen roots, net measurements, three-net comparison, and
replay evidence. The
[historical evaluator](/home/nicu/Sources/chilo/build/chilo-piece-values-evidence-20261205/release/eval_fen)
is retained beside it for exact cross-net evaluation. Historical receipts
preserve the original paths.
