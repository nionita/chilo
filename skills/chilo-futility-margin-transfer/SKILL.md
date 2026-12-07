---
name: chilo-futility-margin-transfer
description: Estimate Chilo forward-futility margins for a new NNUE net by matching a reference net's cut rates on shared search windows and checking the fit on held-out positions. Use when porting an established margin table between nets.
---

# Transfer Chilo futility margins between nets

1. Pick a verified reference net and its effective forward-futility table.
   Prefer a reference whose margins have playing evidence on the comparison
   framework. Record the source, nets, piece tables, current margins, and node
   budget. Another established net can supply a sensitivity check.
2. Freeze comparable near-cutoff windows with exact parent FEN, live `alpha`,
   and remaining depth. Keep whole opening groups in either the development or
   held-out set. See [the window format and runner](references/windows.md) for
   capture details, inputs, and a command that reproduces the r70 case.
3. Run [the fitter](scripts/fit_futility_margins.py). Both nets score the same
   parent FENs against the same `alpha`. At each depth, choose the nonnegative
   integer margin whose cut count on development windows is closest to the
   reference. Chilo cuts when `static_eval + margin <= alpha`, so raising the
   margin makes the gate more conservative. Keep suggestions in net units.
4. Compare inherited and fitted cut rates on held-out windows. Check sparse
   depths, opening versus middlegame, and trace origin before using the fitted
   tuple. Consider keeping an established margin where its held-out fit is
   closer or the suggested change has little support. `--check-margins`
   reports a proposed table alongside the fit.
5. Replay held-out roots from their full move histories at the same fixed
   node budget, using each net's intended piece table. Report actual futility
   cuts, completed depth, and changed best moves. For a sample of changed
   decisions, force the affected move in a deeper full-window search with
   futility disabled. Compare against the original `alpha` and report budget
   failures or reference disagreement. A timed match measures playing
   strength and requires launch authorization.

The fit matches rates on sampled windows. A live search can visit different
positions when the net or margins change. Keep fitted tables, replay results,
and timed strength evidence in the experiment record. On Chilo `develop`, see
`experiments/nnue-common-target-comparison.md` for the r70 case and its evidence.
The note is also available with `git show develop:experiments/nnue-common-target-comparison.md`.
