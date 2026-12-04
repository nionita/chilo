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
