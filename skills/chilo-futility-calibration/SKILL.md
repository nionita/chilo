---
name: chilo-futility-calibration
description: Calibrate Chilo forward-futility margins for an NNUE net by measuring individual margin changes and a combined candidate on paired full-history roots. Use for distance-dependent pruning risk, node savings and Stockfish move checks after choosing a starting table.
---

# Measure Chilo forward-futility margins

## Freeze the question

Read the active search profile and the experiment note in
`experiments/futility-root-distance.md` where available. Pin source, build
flags, net, piece table, hash, search settings and probe. Changing the net
can change the evaluation scale, move ordering and the tree. Recompute
net-specific piece values and starting margins when needed with
`chilo-piece-values` and `chilo-futility-margin-transfer`. Keep that
framework identical in every lane. Record which baseline is being tested.
The g4-1450-900-12 table [0,51,174,501,752] is specific to its experiment.

## Choose a sample and freeze the comparison

Use a seeded, phase-stratified sample with one position per opening, game
and normalized root EPD. Keep the start FEN and full UCI history. Exclude
forced and terminal positions and reproduce the final FEN including clocks.
For confirmation exclude all pilot groups, games, start positions and root
positions. Save the exclusions, source hashes and seed. Freeze a primary
combined candidate before inspecting confirmation results. Treat any
refinement on those roots as exploratory.

Change one margin at a time around the control. A useful starting step is
about 25% of the margin, with a minimum step scaled to the net. At a zero
floor use two positive steps. Add the joint candidate as its own lane.
Smaller margins prune more readily. Effects overlap across depths.

## Run and interpret

Use [the paired runner](scripts/sweep.py) with the project Python environment.
Copy it into an isolated run directory with `roots.json` containing a
`roots` list (id, phase, opening_id, game_id, start_fen, history, fen).
Supply `config.json` with absolute paths for probe, weights and stockfish,
a five-integer base, five lists of trial values in grid, a five-integer
candidate, depth, cap, workers and bootstrap_seed. Use distinct lane tuples.
The runner consumes the flat full-history probe protocol from the bound-flip
pilot. For new builds compile [probe.cpp](scripts/probe.cpp) with the
target engine objects including search, excluding other main functions.
Verify control parity on known roots before measuring. An old binary can
bake in incompatible piece values even if it loads the new weights.

Run `python -u sweep.py` from the copied directory. Follow `run.log` if
redirected, or count the per-root files in `records/`. Repeating the
command resumes completed roots under the identical receipt. Use one
runner per directory. Inspect incomplete roots in `short.json`. The app
uses a fresh process per search, cleared state, the build's default hash,
a fixed depth and a node ceiling. The historical pilot used 24 MiB,
depth 10 and 10M nodes. Check actual depths and caps for each net.

Read `summary.csv` for all-lane and paired completion sets. Positive savings
mean fewer total nodes than control. Include medians, pointwise paired
root bootstrap intervals and changes by phase. Use Stockfish at 200k and
1M nodes per restricted move, one thread and 64 MiB cleared hash, with
25 cp in the same direction at both budgets. Grade from the mover's
perspective. Keep mate and unstable comparisons separate. Count distinct
affected roots across lanes. Report gains and losses separately from
move changes. A noisy result leaves the candidate unresolved. Fixed-depth
savings alone cannot establish timed strength. Record evidence and leave
adoption and match launches to explicit decisions.

## Optional diagnostics for a new net

When investigating risk allocation, rerun these measurements on development
roots before selecting a candidate. Keep actual ply separate from remaining
depth because reductions and extensions change their relationship.

1. With FP off, instrument the final iteration at every eligible later
   non-PV quiet non-checking move. Store ply, remaining depth, x = alpha
   minus static evaluation, final alpha raise after re-searches, child
   work and mate-window status. Verify uninstrumented parity. For each
   margin M, count x >= M and compute the fraction raising alpha among
   those cuts. Report support, coverage, nonmonotone first crossings and
   whole-root uncertainty. Gross subtree work can overlap.
2. To study propagation, sample genuine finite null-window quiet beta
   cutoffs uniformly per root and ply and separately by remaining depth,
   with FP on and off. In isolated replays verify the visit and change
   only its return to alpha after TT/history updates. Track ancestor
   returns and final root effects separately. A skipped move can have
   a substitute. Forced flips and real pruning differ.
3. For a diagnostic weight, multiply hypothetical missed raises per ply
   by the observed move-change frequency at that ply. Show sparse or
   missing bins. Test sensitivity to smoothing, never assume a decay law.
   Check the model with actual margin sweeps and single-depth disable
   comparisons. Measure per-root harm directly before allocating risk.

## Incremental margin and budget studies

For depth-by-depth calibration read experiments/futility-replay-method.md
and experiments/cloud-10k/README.md when present. Freeze shallower margins,
disable deeper FP and vary just the new level including disabled and zero
as distinct controls. Refit for each net and control. Preserve the full
trace, ceiling flags and the actual decision at independently searched
node caps if partial root results are enabled. A longer completed trace
cannot reconstruct an interrupted decision. Compare both lanes at the
same budget. Grade moves independently and retain improvements as well
as losses. Attribute depth effects using the control at candidate depth,
extending the control only after exact prefix checks. Keep incomplete
attribution visible and include those roots in direct comparisons.
Resample whole roots with all lanes and budgets together. Validate on
untouched roots and use a separate timed test for playing strength.
