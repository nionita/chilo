# Forward futility by distance from the root

Given an acceptable probability of choosing a materially weaker root move,
how should Chilo distribute pruning risk through the tree to save the most
search work? The Barbarossa observation motivating this experiment is that
more risk was tolerable at smaller remaining depth. One explanation is that
a mistake farther from the root must survive more ancestor decisions before
it changes the played move. A single distant mistake can still flip a cutoff,
and distant nodes are numerous.

Remaining depth measures the work a cut can skip and how much the skipped move
search can diverge from static evaluation. Ply from the root measures the
distance over which a changed bound would have to propagate. For an unreduced,
unextended path in one iteration, the two sum to the iteration depth. Check
variation in ply at the same remaining depth before interpreting an experiment
as evidence about distance. Reductions, extensions and multiple iterations
can separate them.

## First policy

Keep the existing per-net margin as the intercept at a chosen pivot ply.
Raise it near the root and lower it farther away with a smooth adjustment.
The search gate and its eligibility rules remain the current forward-futility
rules. The integer formula to check is:

```text
offset = pivot_ply - ply
adjustment = sign(offset) * floor(strength * abs(offset) / (width + abs(offset)))
margin = max(0, base_margin[remaining_depth] + adjustment)
cut if static_eval + margin <= alpha
```

Strength is in native evaluation units, width is in plies, and the zero floor
limits additional cuts where the base margin is already small. Zero strength
recovers the baseline. Compare a mild and a stronger shift before tuning
parameters. A depth-only comparator with similar aggregate cut counts can
help test whether any gain comes from using ply rather than from changing
the overall aggressiveness. A ply-only policy is a follow-up if the mixed
policy shows value.

## Trace check

The checker reads frozen eligible visits and reports sampled cuts, cuts
removed, and cuts added for each strength, overall and by origin, ply, and
remaining depth × ply. Use a small trace to establish that both sides of the
pivot activate and that candidate cut coverage stays in the same ballpark.
For a real profile decision, capture fresh visits with the intended net,
piece table, and search budget. Historical near-cutoff windows are suitable
for checking the machinery. Their saved scores and alpha belong to the
trace-generating engines and their sampling affects the observed rates.

```bash
archive="$HOME/Tune/futility/nnue-margin-transfer-20261207"
python3 scripts/check_futility_root_distance.py \
  --windows "$archive/futility/heldout-windows.jsonl.gz" \
  --pivot-ply 5 --width 3 --strength 50 --strength 150 \
  --output /tmp/chilo-futility-root-distance.json
```

Input is JSON Lines, optionally gzip compressed, with integer `depth`,
`ply`, `alpha`, `static`, and `margin` per eligible visit. Optional `origin`
identifies the capture profile. Pass a homogeneous trace to assess one profile.
The script uses the recorded margin for each visit and records the input hash
and trial parameters. The example parameters are illustrative.

### Archived trace smoke

The held-out archive contains 18,432 sampled visits and 11,675 baseline
cuts. With pivot 5 and width 3, strength 50 removed 361 cuts near the root
and added 376 farther out. Strength 150 removed 824 near and added 845 far.
Zero strength reproduced every baseline decision. These are replay counts
from the archived mixed-origin trace.

## Live validation and game screen

A trace replay evaluates decisions on the saved tree. To measure search work
and root risk, implement the adjustment in the live search and run baseline
and candidate on the same full-history roots at the same node budget. Capture
actual cuts by depth and ply, completed search depth, and selected moves.
Keep opening groups together when splitting diagnostics from held-out roots.
Where the selected moves differ, compare both moves with a common deeper
reference, with the same root history. Define a materially weaker move using
a predeclared score gap confirmed at two reference budgets. Report candidate
losses, gains, and unresolved cases over all sampled roots, with uncertainty
by opening group. Estimate local missed-alpha rates separately on changed
cut decisions sampled from both sides of the pivot.

Use paired fixed-node games to screen the two strengths, then retest a
promising setting at another budget before judging timed strength. Freeze
the net, piece values, opening book and other search settings throughout.
## First live probe, 2026-12-17

An isolated instrumented probe ran the documented tilt at strengths 0, 50 and
150 with pivot 5, width 3, and 200,000 nodes per root on 24 saved full-history
roots with distinct opening IDs. It used the frozen g4-1450-900-12 match
framework, weights, piece values and futility table. The zero-strength lane
reproduced the previous instrumented probe's results and trace rows on all
24 roots.

On the 1,152 sampled baseline visits, strength 50 removed 21 cuts below
the pivot and added 21 beyond it. Strength 150 removed 49 and added 52.
In the live trees, total cuts increased by 2.3% and 4.0%, respectively.
The selected move changed on 5 and 6 roots. These move changes are
ungraded. The pilot measures activation and search behavior. A larger
risk-calibration run needs a frozen definition of a materially weaker move,
a common deeper reference, and a declared scale for the risk sweep.

The probe source, runner, input hashes, full histories and logs are in
`build/futility-root-distance-pilot-20261217/` under the main Chilo checkout.
This probe is separate from the UCI and self-play builds for matches.

### Stockfish grading of changed moves

Stockfish 16 searched both moves from the original history at 200,000 and
1,000,000 nodes per forced move, with one thread and 64 MiB hash reset between
searches. Six roots changed, yielding eight distinct baseline–candidate move
pairs and eleven comparisons across the two strengths.

At the 25 cp threshold, 200k flagged four of the five distinct losses seen at
1M. All four were confirmed. The missed loss moved from +8 cp at 200k to
−39 at 1M. The only distinct 1M gain moved from +21 to +27. Two pairs stayed
below threshold at both budgets. Strength 50 had two confirmed losses over
24 roots and strength 150 had three. Neither strength had a confirmed gain
at both budgets. The grades and per-move search records are in
`build/futility-root-distance-pilot-20261217/stockfish-grades.json`.

## Completed-depth pilot conditions

Reuse the 24 full-history roots and frozen g4-1450-900-12 configuration from
the 200k-node pilot. Run separate searches to completed root depths 8 and
10, with a 10-million-node ceiling per search. Report a capped or mate-shortened
search explicitly and restrict same-depth comparisons to completed pairs.
Retain the flat baseline and ply tilts at strengths 50 and 150. Add two
depth-5-only controls at 602 and 902 around the baseline margin of 752.

Count every eligible forward-futility visit and cut by root iteration,
remaining depth, and actual ply. Report the last target iteration separately
from cumulative counts so earlier iterations cannot hide differences in the
depth-5 sample. Preserve per-root counts, selected moves and cumulative nodes.
Use the same Stockfish 16 reference, 25 cp threshold and 200k/1M budgets for
changed root moves from completed pairs. These are calibration roots. Add
a depth-12 lane only if depth 10 still has too little depth-5 coverage.

### Completed-depth pilot results

All 240 Chilo searches reached their target. At depth 8, the flat baseline
used 4,072,760 cumulative nodes. At depth 10 it used 21,530,330. In the
final target iteration, the flat baseline's depth-5 cuts at ply 5 or farther
were 69 of 2,377 across five opening groups at depth 8, and 24,427 of 30,286
across all 24 opening groups at depth 10. Depth 10 supplied substantial
farther-ply coverage in this pilot.

| Policy | Depth 8 node change | Depth 8 confirmed losses | Depth 10 node change | Depth 10 confirmed losses |
|---|---:|---:|---:|---:|
| Tilt 50 | −6.26% | 2 | −15.54% | 2 |
| Tilt 150 | −7.62% | 3 | −17.92% | 3 |
| Depth-5 margin 602 | −0.27% | 0 | +0.48% | 0 |
| Depth-5 margin 902 | +0.17% | 0 | +0.05% | 0 |

Node changes are ratios of cumulative node sums over the same 24 roots.
The tilts produced no confirmed Stockfish gains at either depth. At depth
10, lowering or raising the depth-5 margin changed final-iteration depth-5
cuts from 30,286 to 40,022 or 22,237. Both controls retained every baseline
root move at both completed depths. Zero observed move changes on 24 roots
leaves rare risk unresolved. The isolated depth-5 controls also left total
node cost within half a percent of baseline.

Source, receipts, per-root coverage and Stockfish grades are in
`build/futility-root-distance-depth-pilot-20261217/` under the main checkout.

## 100-root depth-10 calibration

Draw 100 positions with seed 20261217100 from the 4,000 held-out
full-history roots of the piece-value study. The pool contains 1,334 opening,
1,333 middlegame and 1,333 endgame roots from prior match PGNs. Draw 34, 33
and 33 roots, respectively, with one per opening group and game. Exclude
the shallow pilot's positions and starting positions. Replay each selected
move history and exclude terminal or forced positions. These are calibration
roots for this experiment, with phase proportions fixed by design.
The sampler labels phases by remaining non-pawn material. It weights minors,
rooks and queens 1, 2 and 4 across both colors, with opening at 18 or higher,
middlegame from 7 to 17, and endgame below 7.

Compare flat, tilt 25 and tilt 50 at completed depth 10 on the frozen
g4-1450-900-12 configuration from the earlier pilot. Keep the 10-million-node
ceiling and report failures and mate-shortened searches. On completed pairs,
measure cumulative nodes, report final-iteration gate counts, and grade
every changed root move at both Stockfish budgets. Report each phase alongside
the overall result. No strength match follows from the calibration itself.

### Calibration results

The three settings reached completed depth 10 on the same 97 roots.
On the other three roots, all found the same mate and selected the same move
before depth 10. No search hit the node ceiling before reaching its target
or finding mate.

| Policy | Total nodes vs flat | Median per-root change | Changed moves | Confirmed gains | Confirmed losses |
|---|---:|---:|---:|---:|---:|
| Tilt 25 | −0.76% | −0.51% | 11 | 0 | 0 |
| Tilt 50 | −3.92% | −0.60% | 14 | 4 | 0 |

Stockfish graded 19 distinct roots with changed moves. Two changes per tilt
were unstable or borderline across budgets. The other unconfirmed changes
were below 25 cp at both budgets. Phase totals for tilt 25 and tilt 50,
respectively, were +8.68% and +8.45% in the opening, −4.09% and −3.04% in
the middlegame, and −7.03% and −17.84% in the endgame. The larger total
saving for tilt 50 is concentrated in the endgame and exceeds its median
per-root saving. The 100-root draw uses fixed phase quotas, so its aggregate
does not estimate the phase-weighted cost of a practical game. Neither
observing zero losses here nor having observed losses on the smaller pilot
settles the underlying risk.

The sampled roots, frozen schedules, search coverage, and Stockfish grades
are saved under `build/futility-root-distance-calibration-100-20261217/`.

## Single-cut propagation and depth-value pilot

Reuse the 100 frozen calibration roots and the flat g4-1450-900-12 profile.
At iteration 10, sample eligible quiet moves that the baseline would search,
with `static_eval + margin - alpha` between 1 and 160 native units. Exclude
in-check nodes, null subtrees and mate windows. Reservoir-sample one visit
per remaining depth (3, 4 and 5) and near/far band (ply below 5 or at least
5). For each root with both bands represented at the same remaining depth,
choose one such depth at random and run two independent replays. In each
replay force exactly one sampled cut, verifying its ordinal, move, ply,
depth and original window before interpreting the result. Compare completed
depth-10 results with the unmodified tree. Record whether the original move
raised local alpha or cut at beta, and whether the injection changed the
root score or move. Report results conditional on local alpha raises as a
diagnostic because the probability of sampling a useful move can vary by band.

On the same roots, run the flat profile to completed depths 8, 9, 10 and 11,
with a 10-million-node ceiling. Compare adjacent depths on completed pairs.
For an equal-work check, run flat and tilt 50 at 480k nodes with a depth-12
ceiling. Grade changed root moves in all lanes using the same full-history,
25 cp Stockfish criterion at 200k and 1M nodes. Distinct test lanes can share
the same position and move pair, so their observations are dependent. Report
capped, mate-shortened and unmatched cases separately.

This is a pilot for propagation and the value of additional search. A single
injected cut does not measure a joint risk budget, and the 100 roots were
used for earlier calibration. Choosing an allocation or estimating its
held-out root risk requires new roots after fixing the candidate policies.

### Propagation and depth-value results

Sixty-six roots had a completed, same-remaining-depth near/far pair:
34 at depth 3, 13 at depth 4 and 19 at depth 5. All 132 injections preserved
the depth-10 root move and score. Only one sampled quiet move raised local
alpha and reached beta. It was at ply 4, remaining depth 3. Its injected cut
also left the root unchanged. The other 131 visits failed low when searched.
This samples how often arbitrary near-threshold cuts affect the root under
this selection rule. It leaves the propagation probability conditional on
an actual local error unresolved, especially in the far band.

| Flat depth increase | Completed pairs | Changed moves | Confirmed gains | Confirmed losses | Median cumulative node ratio |
|---|---:|---:|---:|---:|---:|
| 8 to 9 | 97 | 12 | 2 | 3 | 1.98 |
| 9 to 10 | 97 | 12 | 3 | 1 | 2.00 |
| 10 to 11 | 95 | 9 | 2 | 1 | 2.04 |

The omitted pairs ended early on mate except one depth-11 search that
reached the safety cap. Confirmed changes require the 25 cp difference at
both Stockfish budgets. The gains and losses are sparse and do not locate
an optimum depth or root-risk budget.

At a nominal 480k-node budget, tilt 50 finished deeper on 14 roots, equally
deep on 76, and shallower on 10. Both settings hit the node budget on 84
roots. Other searches ended on mate or completed depth 12. Tilt 50 changed
15 moves, with four confirmed gains and one confirmed loss. Three gains
came with a higher completed depth and one with a lower depth. The loss
came at the same completed depth. This uses the same calibration roots as
the 100-root fixed-depth comparison.

The evidence is in `build/futility-propagation-pilot-20261217/` under
the main checkout. To measure propagation conditional on a local error,
a future sampler can retain visits that actually raised alpha in the
unmodified search and sample that group separately from failed-low moves.

## Random single-cut propagation with FP on and off

Reuse the 100 phase-balanced full-history roots and frozen g4-1450-900-12
framework. Compare each unmodified depth-10 search with a replay from a
cleared context that skips exactly one randomly chosen quiet move. Run
separate baselines and replays with the adopted FP table and with FP off.
The FP-off probe uses shadow eligibility at remaining depths 1–5, without
executing the normal gate. Both modes sample non-PV eligible quiet
non-checking moves beyond the first ordered move with finite non-mate
bounds. FP-on samples moves that survive the normal gate. FP-off samples
moves the search actually searches, including those a shadow gate would
cut. Other search parameters are shared.

Sample at iteration 10 with two independent reservoir draws: one per
available actual ply and root, and one per available remaining depth and
root. Every draw is uniform over eligible visits in its own bin. Replay
coincident draws once, then use them in their respective tables. Select
sites before observing their local search result. Verify the replay reaches
the same gate visit, move, window, remaining depth and ply. The 10-million
node ceiling applies independently to each search. Report short baselines
and injections explicitly. Record alpha raises, changes in root score or
selected move, and root effects conditional on the original move raising
alpha. The 1–160 native-unit margin-gap subset is secondary.

Use pointwise 95% Wilson intervals per mode, axis and stratum. Each row
contains at most one draw per opening root. Rows across strata, sampling
axes and modes reuse roots and are dependent. Report the two axes separately.
These percentages describe the phase-balanced root and site sampling
procedure. The conditional denominator is the count of sampled local
errors. Zero events give an upper bound rather than zero uncertainty.

### Random propagation results

FP on reached depth 10 on 97 roots, with three mate-shortened searches.
FP off reached it on 94 roots, with five mate-shortened searches and one
node-capped search. All qualifying injection replays reached depth 10.
There were 1,668 FP-on and 1,694 FP-off replays. Across both modes, no
injection changed the root move.

| Remaining depth | FP on, root move changes / draws | 95% upper endpoint | FP off, root move changes / draws | 95% upper endpoint |
|---|---:|---:|---:|---:|
| 1 | 0 / 96 | 3.85% | 0 / 94 | 3.93% |
| 2 | 0 / 96 | 3.85% | 0 / 94 | 3.93% |
| 3 | 0 / 96 | 3.85% | 0 / 94 | 3.93% |
| 4 | 0 / 95 | 3.89% | 0 / 93 | 3.97% |
| 5 | 0 / 95 | 3.89% | 0 / 93 | 3.97% |

The actual-ply samples covered plies 2–19. At ply 4 with FP on, one
injection changed the root score by seven native units while retaining the
same move. This is 1/91 or 1.10% (pointwise Wilson 95% interval 0.19–5.96%).
The skipped move had failed low. The remaining-depth reservoirs chose
different visits and produced no root score changes.

The actual-ply reservoirs sampled 113 alpha raises with FP on and 44 with
FP off. None changed the root score or move when skipped. Those counts
are spread across ply bins and reuse roots. The upper endpoints for
conditional propagation are much wider than those for all injections.
For example, ply 9 with FP on had 0/12 propagations after an alpha raise
(upper endpoint 24.25%). The observations are too sparse to fit an
exponential decay or compare the decay rate between modes.

The probe, receipts, per-root samples and complete pointwise intervals
for both axes are in `build/futility-random-propagation-100-20261217/`.

## Random beta-to-alpha return errors

The move-skip pilot rarely disturbed a local decision. To measure propagation
conditional on a wrong bound, sample actual fail-high returns during iteration
10 of the same 100 full-history roots. Use the same frozen g4-1450-900-12
engine, 24 MiB hash, 10M node ceiling and forward futility settings (on with
[0,51,174,501,752] or off). Verify each original result against the move-skip
pilot, including both node counts. Exclude short searches from propagation.

At a non-PV node with a non-mate null window and remaining depth 1–5, require
a later quiet move that gives no check and actually causes a beta cutoff.
The move must have been searched. In the FP-on lane this excludes moves the
margin already prunes. In each lane draw one such event uniformly per root
and represented ply, and separately per root and represented remaining depth
(seed 20261217203 plus zero-based root index). Reuse identical events across
the two draws. A root has equal weight within a row regardless of its tree
size. The two axes and the two lanes reuse roots.

Replay one event at a time, verify its ordinal, move, window, depth, ply and
margin gap, then return alpha instead of beta from the selected invocation.
The difference of one native unit reverses the null-window decision. The
ordinary table and history updates inside that node have already occurred.
This isolates the effect of a wrong return. A real pruning mistake can also
alter those updates, the work budget and which siblings get searched.

Compare returns up the original call stack through ply 1. Count both changed
returns at each step and uninterrupted chains where every intervening return
differs. Compare final root score and move separately, since re-search and
shared state can affect the final result even after equal returns. Report
pointwise 95% Wilson intervals per row. For a common denominator over four
successive ancestors, restrict the remaining-depth draws to ply >= 5.
Grade changed moves from the original history at 200k and 1M Stockfish
nodes per move, requiring 25 cp in the same direction at both budgets.

### Bound-flip pilot results

All 200 unperturbed searches reproduced the earlier results. At depth 10
there were 97 qualifying roots with FP on and 94 with FP off. One FP-off
replay (opening-21, remaining depth 4, ply 7) stopped at depth 9 at the
10M ceiling and is excluded. Of 1,546 completed FP-on injections, 296
changed the parent return, 29 the root score and 10 the move. Of 1,531
completed FP-off injections, 222 changed the parent return, 11 the root
score and one the move. These are descriptive totals over repeated roots.

Each table gives completed draws and counts of changes at the parent,
final root score and final root move. The two tables sample separately.

| Remaining depth | On n | Parent | Score | Move | Off n | Parent | Score | Move |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 96 | 13 | 0 | 0 | 94 | 8 | 1 | 0 |
| 2 | 96 | 20 | 1 | 0 | 94 | 14 | 0 | 0 |
| 3 | 95 | 20 | 3 | 1 | 93 | 16 | 2 | 0 |
| 4 | 93 | 22 | 3 | 1 | 92 | 21 | 1 | 0 |
| 5 | 92 | 22 | 11 | 3 | 91 | 13 | 3 | 0 |

| Ply from root | On n | Parent | Score | Move | Off n | Parent | Score | Move |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 38 | 1 | 2 | 1 | 37 | 0 | 0 | 0 |
| 3 | 80 | 11 | 1 | 1 | 81 | 16 | 3 | 0 |
| 4 | 87 | 11 | 0 | 0 | 87 | 13 | 0 | 0 |
| 5 | 93 | 18 | 2 | 1 | 93 | 11 | 2 | 1 |
| 6 | 94 | 15 | 0 | 0 | 93 | 16 | 0 | 0 |
| 7 | 95 | 24 | 1 | 2 | 93 | 20 | 0 | 0 |
| 8 | 95 | 16 | 0 | 0 | 93 | 14 | 0 | 0 |
| 9 | 95 | 22 | 3 | 0 | 93 | 10 | 0 | 0 |
| 10 | 94 | 18 | 1 | 0 | 92 | 12 | 0 | 0 |
| 11 | 86 | 23 | 1 | 0 | 85 | 12 | 0 | 0 |
| 12 | 70 | 18 | 0 | 0 | 70 | 8 | 0 | 0 |
| 13 | 57 | 9 | 0 | 0 | 58 | 9 | 0 | 0 |
| 14 | 43 | 6 | 0 | 0 | 44 | 5 | 0 | 0 |
| 15 | 26 | 5 | 0 | 0 | 28 | 1 | 0 | 0 |
| 16 | 23 | 3 | 0 | 0 | 18 | 0 | 0 | 0 |
| 17 | 13 | 1 | 0 | 0 | 10 | 1 | 0 | 0 |
| 18 | 2 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| 19 | 2 | 0 | 0 | 0 | 2 | 1 | 0 | 0 |

With FP on at remaining depth 5, 11/92 changed the root score (11.96%,
95% Wilson 6.81–20.15%) and 3/92 changed the move (3.26%, 1.12–9.15%).
The corresponding FP-off move count was 0/91 (0–4.05%). The lanes
draw from different trees and different eligible events.

At remaining depth 5 and ply >= 5, the uninterrupted chain reached the
first through fourth ancestors in 20, 10, 7 and 6 of 65 FP-on draws
and 11, 5, 2 and 1 of 70 FP-off draws. Only four of the eleven move
changes across both axes and lanes had changed returns all the way to
ply 1. Four had an unchanged immediate parent. The results show early
attenuation but do not establish an exponential law for root move risk.

Stockfish graded 11 changes on nine roots. Eight stayed within 25 cp
at both budgets. With FP on, middlegame-21 was borderline (-25/-21 cp),
middlegame-24 improved (+155/+145 cp) and opening-29 lost (-35/-25 cp).
The loss changed e7e8 to f7f8 after a flip at ply 2, remaining depth 5.
Its static evaluation exceeded alpha by 53 native units (gap 805 less
margin 752). Even a zero margin would have searched this move. The
forced error measures sensitivity and cannot estimate losses from a
specific margin change without measuring which cutoffs that change hides.

Local evidence lives in build/futility-bound-flip-100-20261217/ including
receipt.json, results.jsonl, review.json, percentages.csv, hops.csv,
grades.json, the instrumented source and analysis scripts. No change to
playing settings or margin recommendation follows from this pilot.

## Local missed-alpha risk across margins

Before fitting a root risk budget, measure how frequently each hypothetical
gate would hide a useful quiet move. Reuse the frozen g4-1450-900-12
framework, 24 MiB hash, cleared context and all 100 phase-balanced histories.
Disable forward futility. Search depth 10 with a 10M node ceiling. Check move,
score, depth and both node counts against the prior FP-off run. List short
roots and exclude them from estimates. Use only the final iteration.

Collect every non-PV quiet non-checking move after the first ordered move at
remaining depths 1–5. Keep actual ply, x = alpha minus static evaluation,
whether the final move search raised alpha after normal reductions and
re-searches, and child nodes including re-searches. Check coverage against
the earlier finite-window samples. Count eligible visits, including repeats.
For every nonnegative integer margin M with support, a hypothetical cut is
x >= M. Report by remaining depth and by depth with actual ply.

* Coverage is hypothetical cuts divided by eligible visits.
* Local risk is alpha raises among hypothetical cuts divided by those cuts.
  A raise can have a substitute move. It need not change the node return.
* Gross work is the sum of child nodes behind the gate. Nested cuts can
  overlap and search decisions would change. Do not add across depths or
  treat this as measured search savings.

Compare [0,51,174,501,752] with the smallest nonnegative margins meeting
empirical local risk targets 0.1%, 0.25%, 0.5%, 1%, 2% and 5%. Report support,
avoid interpreting empty samples as zero risk and check for nonmonotone
curves. Use 2,000 whole-root bootstrap resamples for pointwise 95% intervals
(seed 20261217204), keeping visits together and weighting by visits in
each replicate. Intervals at selected margins are descriptive and zero-event
bootstrap intervals cannot establish safety.

For later optimization, model expected damaging errors as the sum over
depth and ply of cut count times local error probability times conditional
move-change probability times conditional probability of a confirmed 25 cp
loss. Test the mapping to per-root risk with real policies before using it.
Maximize measured work saved under a root risk budget, then compare the
benefit from extra depth against damage as the budget varies. The earlier
forced bound flips alone cannot supply those conditional probabilities.

### Local risk results

All 100 baseline comparisons matched. The 94 depth-10 roots contributed
16,932,188 eligible visits. Finite-window visit counts matched the random
sampler at all five depths per completed root. Short roots were endgame-19,
endgame-22, middlegame-07, middlegame-13, middlegame-18 and middlegame-28.

| Depth | Margin | Coverage | Raises / cuts | Risk % | Bootstrap 95% in % | Gross nodes |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | 84.82% | 18,041 / 8,727,684 | 0.2067 | 0.1678–0.2566 | 8,645,646 |
| 2 | 51 | 80.23% | 3,650 / 3,058,737 | 0.1193 | 0.1013–0.1389 | 16,120,656 |
| 3 | 174 | 65.25% | 287 / 1,168,005 | 0.0246 | 0.0191–0.0304 | 4,416,048 |
| 4 | 501 | 45.26% | 17 / 328,860 | 0.0052 | 0.0019–0.0096 | 1,573,795 |
| 5 | 752 | 29.81% | 4 / 93,506 | 0.0043 | 0–0.0095 | 619,353 |

The smallest margins meeting 0.1% were [26,67,42,74,81]. At 0.25% they
were [0,3,0,0,0]. At 0.5%, 1%, 2% and 5% all were zero. Curves have local
increases so first crossings do not guarantee every larger margin qualifies.
Excluding 256,725 mate-window visits gives [27,68,43,75,81] at 0.1%.
Only three roots contributed the four depth-5 raises at margin 752.
At margin 81 the corresponding count was 207 in 212,054 hypothetical cuts.
Equal per-cut probabilities do not equalize the cost at the root.

The local directory build/futility-local-risk-100-20261217/ contains run.py,
probe sources, receipt.json, per-root binary observations (little-endian
int32 x and node count, then uint8 depth, ply, raised and finite), results.jsonl,
analyze.py, check.py, curves.csv, targets.csv, by-ply.csv, finite.csv and
SHA256SUMS. The ply file stores each observed nonnegative x as the inclusive
upper endpoint of a constant interval plus zero and the current margin.
No playing settings changed.

## Distance-weighted risk and single-depth comparisons

Use the 94 histories completing both FP modes to join the final-iteration
local observations to the bound-flip pilot. Restrict both to finite windows.
The exposure at remaining depth d and actual ply p is the number of moves
raising alpha behind the current gate on the FP-off tree. Weight each such
count by how often an injected wrong bound at p changed the root move.
Sum by d and normalize over all depths. Use the independent ply reservoir
only. A second calculation smooths propagation as exp(a + b p) fitted by
Poisson regression with log draws as offset. Estimate the two FP modes
and score and move outcomes separately. For sensitivity, resample paired
whole roots 2,000 times (seed 20261217205). Omit undefined shares and
report replicate counts. Sparse outcomes limit bootstrap inference.

This assumes that at the same ply a missed quiet move behaves like a
forced wrong return, irrespective of remaining depth, margin gap or search
state. It also ignores overlap among hypothetical cuts. These normalized
weights are diagnostic. They do not measure probabilities of a weaker
root move. In particular, FP-on flips sample quiet cutoffs that survived
the gate, whereas the local counts come from moves it would hide.

For a direct check, replay all 100 histories at depth 10 under the frozen
[0,51,174,501,752] profile. Disable the gate at each remaining depth in
turn throughout iterative deepening by setting just its margin to 1,000,000
and verify zero cuts at that depth. Reproduce the original FP-on search
including node and cut counts. Use the existing FP-off run for the joint
comparison. Keep the 10M ceiling and grade each changed move from the
original history using Stockfish 16 at 200k and 1M nodes per move. A gain
or loss means enabling the gate improves or worsens the move by >=25 cp
at both budgets. Calculate 1 minus total enabled nodes divided by total
disabled nodes on completed pairs, with whole-root percentile intervals
(2,000 draws, seed 20261217206). Also compare the common complete set.
Effects interact through search order, history, TT and multiple iterations.
They cannot be summed or used as derivatives of small margin changes.

### Distance weighting and direct results

In the FP-on ply draws, 2/203 changed the root move at plies 2–4, 3/277
at 5–7 and 0/591 at 8–19. The far group still produced five score changes.
These descriptive bands reuse roots. The corresponding FP-off counts were
0/205, 1/279 and 0/594. Of 21,995 hypothetical finite-window local raises,
16,249 occurred at ply 8 or farther. The fitted FP-on move rate multiplied
by 0.71 per additional ply. Only five events informed this estimate and
16/2,000 bootstrap samples contained none. The FP-off fit has just one
event with 737 empty resamples. Neither establishes a decay law.

| Depth | Local raises | Mean ply of raises | FP-on move weight share by ply | Exponential share |
|---|---:|---:|---:|---:|
| 1 | 18,041 | 8.87 | 69.26% | 76.76% |
| 2 | 3,646 | 7.88 | 26.18% | 21.25% |
| 3 | 287 | 7.37 | 4.20% | 1.82% |
| 4 | 17 | 6.53 | 0.31% | 0.14% |
| 5 | 4 | 7.00 | 0.05% | 0.03% |

All 600 new searches completed their attempts and reproduced every original
control. The following comparison uses the 94 roots reaching depth 10 in
every lane, including FP off. Stockfish graded 72 comparisons on 30 roots.

| FP enabled | Nodes saved (95% interval) | Nodes saved per move change | Move changes | Gains | Losses |
|---|---:|---:|---:|---:|---:|
| 1 | 27.29% (19.32–33.73) | 913,137 | 18 | 2 | 2 |
| 2 | 38.64% (31.48–45.36) | 1,622,332 | 17 | 3 | 1 |
| 3 | 20.22% (13.79–25.74) | 1,233,614 | 9 | 2 | 0 |
| 4 | 2.98% (-2.38–7.83) | 192,161 | 7 | 2 | 2 |
| 5 | 2.19% (-0.43–4.90) | 245,135 | 4 | 1 | 0 |
| All | 55.71% (50.81–59.75) | 3,240,737 | 17 | 1 | 2 |

Depths 4 and 5 are sensitive to population. Including all 97 completed
pairs for each gives 9.37% and 5.13% savings. All FP used 43,794,227
nodes versus 98,886,755 with FP off. The two confirmed losses were
middlegame-24 (-155/-145 cp) and endgame-33 (-25/-30 cp). The gain was
opening-23 (+27/+29 cp). Two other changes were borderline. Disabling
either depth 1 or 4 recovered the same middlegame-24 move. Counting
those effects twice would overstate the number of affected roots.

Distance alone underrepresents the observed influence of depths 3–5 in
the direct comparison. The weighting and whole-policy comparisons have
different interventions. Use direct policy measurements before allocating
risk. The evidence is too sparse to rank damage or adopt new margins.
Local evidence is in build/futility-risk-budget-100-20261217/ including
distance.csv, sensitivity.csv, models.csv, direct.csv, grades.json, raw
results, receipt, scripts and SHA256SUMS. Code 6 in grades means all FP.

## Marginal changes around the g4-1450-900-12 table

Replay the same 100 histories at depth 10 with a 10M ceiling and 24 MiB
hash. Use the frozen probe, net and search parameters of the single-depth
comparisons. Verify each control against its FP-on receipt including both
node counts and the five cut counts. Keep four margins fixed and change
one entry throughout iterative deepening. The margin function floors at
zero. Use two positive steps at depth 1, a 25-unit minimum step at depth 2
and roughly quarter-margin steps at depths 3–5.

| Remaining depth | Control | Trial A | Trial B |
|---|---:|---:|---:|
| 1 | 0 | 25 | 50 |
| 2 | 51 | 26 | 76 |
| 3 | 174 | 129 | 219 |
| 4 | 501 | 376 | 626 |
| 5 | 752 | 562 | 942 |

Compare total nodes saved relative to control across roots completing all
11 settings, then check every available completed pair. Use 5,000 paired
root bootstrap draws (seed 20261217207) for pointwise percentile intervals.
Report the median per-root saving too. For each changed move, grade trial
minus control with the same full history, Stockfish 16, 200k and 1M nodes
per move and 25 cp criterion at both budgets. Reuse verified grades from the
previous comparison for identical roots and moves. Report direction from
the trial's perspective. The FP-off local-risk curve is context only.
This calibration reuses roots and cannot establish playing strength.

### Margin sweep results

All 1,100 searches ran and all 100 controls reproduced. The same 97 roots
completed every setting. Middlegame-07, middlegame-18 and middlegame-28
fell short throughout. Control work was 57,805,873 nodes. Positive values
below mean the trial searched fewer nodes.

| Depth | Trial | Saved % | Pointwise 95% interval in % | Median % | Move changes | Gains | Losses |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 25 | -1.95 | -7.68 to 4.08 | -1.88 | 17 | 5 | 1 |
| 1 | 50 | -3.54 | -9.28 to 2.13 | -2.45 | 17 | 2 | 4 |
| 2 | 26 | 3.26 | -1.95 to 8.36 | 2.13 | 7 | 0 | 1 |
| 2 | 76 | -2.71 | -9.50 to 3.53 | -2.14 | 14 | 2 | 0 |
| 3 | 129 | 0.45 | -5.16 to 5.83 | 0.34 | 9 | 0 | 1 |
| 3 | 219 | -1.10 | -8.21 to 4.60 | -0.56 | 6 | 1 | 1 |
| 4 | 376 | 2.12 | 0.30 to 4.60 | 0.61 | 4 | 1 | 0 |
| 4 | 626 | -0.55 | -1.91 to 0.91 | -0.53 | 5 | 0 | 0 |
| 5 | 562 | 0.54 | -1.37 to 2.26 | 0.29 | 2 | 0 | 1 |
| 5 | 942 | -1.19 | -2.74 to -0.04 | -0.36 | 3 | 0 | 0 |

Stockfish graded 84 changes on 26 roots using 47 cached and 14 new
root-move evaluations at both budgets. The 11 gains arose on six roots
and nine losses on four. Five trials share the middlegame-24 gain and
five share the opening-24 loss. Two changes were borderline and 62 below
threshold. Margin 376 at depth 4 saved nodes on 80/97 roots and 2.60%
in aggregate on the prior 94-root intersection. All ten savings estimates
retained their signs on that subset. Depth 1 at 25 deserves separate
consideration for move quality. No combined policy was tested. The
intervals are unadjusted for multiple comparisons and the positions have
been reused extensively. No adoption or strength claim follows.

Local evidence in build/futility-margin-sweep-100-20261217/ includes the
receipt, raw searches, move journal, grades.json, summary.csv, sensitivity.csv,
scripts and SHA256SUMS.

## Fresh confirmation of the joint candidate

The reusable skill `chilo-futility-calibration` and its paired runner were
committed as 3299b9c before drawing the confirmation sample. Build the
standalone probe with the original g4-1450-900-12 objects, including search,
and the frozen build flags. On two previous pilot histories, all 22
overlapping control and single-margin searches reproduced their moves,
scores, depths, node counts and cut counts. The four overlapping Stockfish
scores matched. A second invocation reused the completed records.

Primary comparison is [25,26,174,376,752] vs [0,51,174,501,752]. Repeat the
ten individual trials as secondary diagnostics. No joint tuning on this set.
Use the same 10M ceiling, depth 10, 24 MiB and Stockfish protocol as above.
Use completed pairs for the primary comparison and show the intersection
across all 12 settings as a sensitivity check. Resample pairs by root 5,000
times (seed 20261217301). Report total and median work, confirmed losses and
gains, unstable changes and phase breakdown. Keep any revised tuple exploratory.

Sample 300 histories with seed 20261217300 from the same 4,000-root
piece-value held-out pool. Exclude start and root EPDs from the earlier
24-root pilots and the 100-root sample, plus the 100-root opening and game
IDs. All 300 have distinct game IDs, opening IDs, start EPDs and root EPDs.
Select 100 per corpus phase. Median piece counts were 27, 17 and 8 for
opening, middlegame and endgame. The phase tags are inherited and can
overlap in material. This is fresh for the margin sweep within the same
source population. It is not independent of every historical Chilo study.

### Confirmation results

All 3,600 searches ran. Endgame-confirm-020 and middlegame-confirm-032
hit the cap below depth 10 in all settings. Endgame-confirm-089 also fell
short for the candidate and depth-2 margin 26. It retained the same mating
move. The primary comparison and the all-lane intersection both have 297
roots. The baseline used 184,632,705 nodes and the candidate 179,526,693.
Savings were 2.77% (95% paired bootstrap -1.32% to 6.58%) with median
3.43%. The candidate saved nodes on 179 roots. Removing any one root
gave aggregate savings between 2.15% and 3.48%.

| Phase | Pairs | Saved % | Move changes | Gains | Losses |
|---|---:|---:|---:|---:|---:|
| Opening | 100 | 3.45 | 13 | 2 | 1 |
| Middlegame | 99 | 4.60 | 16 | 3 | 3 |
| Endgame | 98 | -3.00 | 22 | 1 | 2 |
| Overall | 297 | 2.77 | 51 | 6 | 6 |

The confirmed-loss rate was 2.02% of completed pairs (Wilson 95% interval
0.93–4.34%). Of the other changed moves, 25 were below threshold at both
budgets, 12 unstable and two had mate scores. On endgame-confirm-067 both
moves won by mate (5 vs 6). On endgame-confirm-063 Stockfish at 1M rated
the control b4c3 at -614 cp and found mate against the candidate b4a4 in
26. This is a material warning even though it falls outside the cp rule.
The control move's game-theoretic outcome is unknown.

| Depth | Trial | Saved % on common roots | Move changes | Gains | Losses |
|---|---:|---:|---:|---:|---:|
| 1 | 25 | -0.96 | 42 | 3 | 4 |
| 1 | 50 | -3.63 | 41 | 6 | 4 |
| 2 | 26 | -0.44 | 38 | 6 | 4 |
| 2 | 76 | -3.91 | 44 | 6 | 4 |
| 3 | 129 | 0.32 | 24 | 4 | 4 |
| 3 | 219 | -2.56 | 20 | 3 | 2 |
| 4 | 376 | 0.52 | 8 | 2 | 0 |
| 4 | 626 | -0.81 | 8 | 0 | 1 |
| 5 | 562 | 0.76 | 5 | 0 | 1 |
| 5 | 942 | 0.25 | 10 | 2 | 3 |

The pilot gain count for depth 1 at 25 and total work saving for depth 2
at 26 did not repeat. The latter saved a median 2.41% per root. Depth 4 at
376 saved nodes on 215/297 roots but its aggregate interval spans -1.07%
to 1.95%. The conservative refinement [0,51,174,376,752] preserves the
other margins and was measured directly above. It is an exploratory choice.
Neither tuple has established a strength advantage. Retain the control.
Across 11 comparisons the 291 move changes occurred on just 93 roots.

The run directory build/futility-margin-confirm-300-20261217/ contains
roots.json, receipt.json, build inputs, records/, summary.csv, changes.csv,
short.json, audit.py and SHA256SUMS. The first smoke attempt stalled during
Stockfish setup. The corrected timed UCI reader passed smoke2 and resume
before the primary run. The installed skill matches the committed copy.

## Risk uncertainty and timed results, 2026-12-18

The 400 histories support different comparisons. Only 94 pilot roots have
complete FP-off local counts and both propagation lanes. For each tuple
count finite-window alpha raises behind the hypothetical gate by actual ply,
multiply by the FP-on probability of a root move change after a forced
wrong bound at that ply and sum. Normalize by the original weighted sum.
Resample whole roots jointly 10,000 times, refitting the log-linear Poisson
curve and recomputing the original denominator each time (seed 2026121801).
Only five of 1,071 ply draws changed the move. Report pointwise percentiles
conditional on a defined ratio (9,944 exponential and 9,836 raw draws).

| Tuple | Missed raises by remaining depth | Relative index (95%) | Raw ply rates (95%) |
|---|---|---|---|
| Original | 18041,3646,287,17,4 | 1 by definition | 1 by definition |
| Joint | 8485,5496,287,40,4 | 0.715 (0.651–0.884) | 0.776 (0.705–0.950) |
| D4-376 | 18041,3646,287,40,4 | 1.0022 (1.0003–1.0088) | 1.0033 (1.0000–1.0074) |

These intervals measure sampling uncertainty within a shared-tree model.
They omit policy interactions, transfer from artificial flips and the
conditional severity of a changed move. Absolute damaging root risk remains
unidentified. The previous direct comparisons showed more deep influence
than predicted by this model.

Fresh paired Wilson 95% intervals for Joint vs original are 13.31–21.87%
for 51/297 move changes and 0.93–4.34% for 6/297 confirmed losses. D4-376
gave 8/298 changes (1.37–5.21%) and 0/298 losses (0–1.27%). Mate cases
remain separate. Pilot D4 had 0/97 losses (0–3.81%). Pooling descriptively
gives 0/395 (0–0.96%), subject to selection on the pilot. Joint was not
tested as a combined tuple on the original 100. At 1% event prevalence,
roughly 1,522 independent roots give a nominal 0.5 percentage point 95%
half-width by normal approximation. This ignores model uncertainty.

Both 10+0.1 matches used the same 600 opening pairs, 24 MiB, concurrency
two and no tablebases. Each PGN has 1,200 normal results. Joint scored
331/358/511 W/L/D (-7.82 ± 13.96 Elo), D4-376 342/336/522 (+1.74 ± 13.98).
Resampling the same opening indices for both matches yields D4 minus
Joint +9.56 Elo (95% -9.86 to +29.55). Both results are inconclusive.
No adoption or increased risk budget follows. Evidence is under
~/fastchess/matches/g4-{joint,d4-376}-vs-original-20261217 and
build/futility-risk-intervals-20261218/{analyze.py,report.txt}.

## Expanded risk calibration, 2026-12-18

The earlier 4,000 held-out histories had only 495 distinct openings. Draw
2,000 fresh histories from the 20,000 development rows of the same piece
value corpus (seed 2026121802). Exclude prior pilot and 400-sample start
and root EPDs, plus the 400 opening and game IDs. Prioritize groups with
fewer phase choices, randomizing ties and balancing quotas. Require distinct
starts, roots, games and opening IDs. Replay histories and exclude forced
and terminal positions. The resulting 667 opening, 667 middlegame and 666
endgame roots are a stratified calibration set. They do not form a new
held-out strength test.

Reuse the frozen g4-1450-900-12 probes and original [0,51,174,501,752] FP
table. Repeat the depth-10, 10M-ceiling local census and both bound-flip
lanes, one draw per represented actual ply and per remaining depth
(seed 2026121803 plus shuffled index). Compare the two independent FP-off
baseline measurements. Preserve short searches and exclude them from
matched risk estimates. Six low-priority workers checkpoint per root.
The run directory is build/futility-risk-2000-20261218/. Follow run.log
and analysis.log. After interruption verify SHA256SUMS, check locks and
restart launch.sh then finish.sh in the background. Respect STOP.

The queued analysis computes finite-window local curves on 25 margin
points, Wilson intervals by propagation stratum, and relative move-change
weights with paired whole-root bootstrap (5,000 draws, seed 2026121804).
For each budget 0.75, 1, 1.1, 1.25, 1.5 and 2 times original, screen all
3,125 combinations on the FP-on exponential model. Maximize gross work
behind hypothetical cuts under each point-estimate ceiling. Intervals for
selected combinations omit selection uncertainty. Gross nodes can double
count nested cuts. These are exploratory candidates requiring direct policy
replay and damage grading before any strength test. Ignore the separate
smoke directory, which tests analysis code with synthetic events if needed.

### Expanded calibration results

All 2,000 records and outputs passed checksum verification. Both baselines
reached depth 10 on 1,978 roots. All 64,444 distinct injection replays
completed depth 10. The FP-on remaining-depth reservoirs changed the move
1/1977, 6/1970, 6/1963, 11/1954 and 17/1906 times respectively.
Original finite-window missed-alpha rates in percent were 0.19555, 0.09810,
0.01976, 0.00510 and 0.00307.

On common roots the ply samples had 63 FP-on and 53 FP-off move changes.
The exponential per-ply factors were 0.813 (95% 0.722–0.887) and 0.673
(0.560–0.769). Dropping ply 2 gives 0.899 (0.812–0.973) with FP on.
See sensitivity.py and sensitivity.log in the run directory. The distance
association is sensitive to near-root observations.

Relative to original, the FP-on exponential index for Joint was 0.640
(0.623–0.658) and D4-376 1.00107 (1.00084–1.00140). Raw ply weighting
gave 0.620 and 1.00089. These are move-change indices only.

| Ceiling | Gross-work maximizing margins | Index (pointwise 95%) |
|---|---|---|
| 0.75 | 40,0,74,251,372 | 0.720 (0.691–0.757) |
| 1.00 | 25,0,74,251,372 | 0.856 (0.829–0.891) |
| 1.10 and 1.25 | 10,0,74,251,372 | 1.082 (1.058–1.112) |
| 1.50 and 2.00 | 0,0,74,251,372 | 1.307 (1.286–1.334) |

All selected margins at depths 2–5 hit the grid floor. Refine the grid
near the original budget and check actual policy changes before adopting
any tuple. Gross work overlaps, and no new playing evidence was collected.

## Fitted risk redistribution and direct verification

Use the 2,000-root census. Reserve 100 randomly drawn roots per phase
before fitting (seed 2026121805). Earlier aggregate diagnostics included
these roots, so this is an internal split. Use remaining common complete
roots to fit propagation and curves. Freeze replay tuples before scoring
reserved roots. Keep original depth, ceiling, history and reference grades.

For each depth and margin sum hypothetical missed raises weighted by
exp(b times ply) on finite windows. Estimate b by Poisson regression on
the FP-on ply draws. Normalize by the original total risk index. Use
gross child work behind cuts for the savings curve. Both curves decrease
with margin. Fit exponential, shifted power and monotone cubic Hermite
curves. Compare prediction error at intermediate margins omitted from
the fit. Use monotone interpolation for the primary search to preserve
observed shape. Bootstrap whole roots for uncertainty, refitting decay.

At a smooth interior solution the derivative ratios S'/R' must agree.
That condition alone can also identify a minimum. An exponential pair
gives diminishing savings per unit of risk only if k/b < 1 (positive
decay constants). Zero slopes, bounds, integer margins and nonconvexity
require separate handling. Replace the exact equality with a ceiling and
report unused risk. Search all combinations on a finite grid including the
original table. Optimize at 75, 100, 110, 125, 150 and 200 percent. Verify
the distinct 100, 110 and 125 percent choices by direct paired searches
with Stockfish grades. Compare predicted gross and measured net work,
and distinguish forced move-change sensitivity from 25 cp damage.
No match or adoption follows automatically.

### Fitted curves

1,682 of 1,700 fitting histories completed both baseline searches. The
FP-on per-ply factor was 0.784 (95% 0.686–0.866). Normalize each depth's
risk and gross work to the respective original sum across five depths.
Fit 11 evenly spaced integer knots per depth plus the original margin,
using exponential A exp(-b m), shifted power A (1 + m/c)^(-b) and
monotone piecewise cubic Hermite interpolation (PCHIP). At remaining
integer margins PCHIP had lowest RMSE on 9 of 10 curves. For depth-5 risk
the power law had 0.66% versus 1.21% PCHIP error relative to the zero-margin
value. These errors check interpolation within fitting roots.

| Depth | Original risk share % | Share at 100% budget, % of original total | Original marginal efficiency (95%) |
|---|---:|---:|---:|
| 1 | 81.14 | 21.19 | 0.0375 (0.0355–0.0398) |
| 2 | 17.13 | 44.97 | 0.577 (0.518–0.636) |
| 3 | 1.56 | 17.05 | 1.99 (1.68–2.34) |
| 4 | 0.15 | 11.04 | 11.63 (7.67–21.17) |
| 5 | 0.027 | 5.44 | 47.53 (27.91–163.80) |

The units are percentage points of original gross work per percentage
point of original risk index. These are local derivatives, not average
efficiency over a finite move. Search margins up to [50,100,200,510,800]
in steps [1,2,5,10,10] plus original values. Splitting depths 1–3 from
4–5 and indexing best feasible suffixes covers 484,074,864 combinations.
Depth 1's maximum fitted efficiency (0.102) is below the depth 2 minimum
(0.193). At the original ceiling all other margins reach their lower bound.
This explains the boundary solution in the model.

| Ceiling % | Margins | Census index % (95%) | Gross work % of original |
|---|---|---:|---:|
| 75 | 50,26,5,0,0 | 74.9 (68.0–85.3) | 137.0 |
| 100 | 42,0,0,0,0 | 99.7 (91.6–112.1) | 142.7 |
| 110 | 30,0,0,0,0 | 109.3 (101.2–121.4) | 143.4 |
| 125 | 18,0,0,0,0 | 123.6 (115.7–135.5) | 144.3 |
| 150 | 4,0,0,0,0 | 149.8 (142.1–161.3) | 145.4 |
| 200 | 0,0,0,0,0 | 159.6 (152.2–170.9) | 145.8 |

Pointwise intervals resample complete fitting roots 2,000 times (seed
2026121807), refit the decay and hold selected margins fixed. The 296
reserved roots with complete original and FP-off searches gave indices
100.3%, 109.9% and 124.4% for the three replay candidates using frozen
decay. This checks transport of the index only. Gross work can count a
node multiple times. Its percentage change cannot predict net savings
directly.

### Direct checks of fitted choices

All 1,200 searches completed their attempts. Middlegame-0111 fell short of
depth 10 in all four lanes. All original results reproduced the prior
FP-on baselines. On the other 299 roots the original used 184,045,545 nodes.
Changes are relative to original at equal depth. Grades use Stockfish
200k and 1M with 25 cp confirmation at both budgets. Each trial had six
mate comparisons outside the cp rule. Node intervals use 5,000 paired
root resamples. Gains and losses can recur on the same histories.

| Ceiling | Saved nodes % (95%) | Changed | Gains | Losses | Below threshold | Unstable |
|---|---|---:|---:|---:|---:|---:|
| 100% | 24.80 (18.53–30.69) | 89 | 11 | 16 | 36 | 20 |
| 110% | 27.57 (21.87–32.86) | 83 | 12 | 14 | 32 | 19 |
| 125% | 27.11 (21.29–32.40) | 85 | 11 | 16 | 37 | 15 |

Use a common FP-off move as an additional reference on 296 complete
histories. Original differed 63 times (13 losses), the 100% policy 94
(21 losses), 110% 88 (19 losses), 125% 90 (19 losses). At nominal equal
risk the move-change rate increased 10.47 percentage points (paired 95%
5.07–16.22) and the loss rate increased 2.70 points (-0.34 to 6.08).
The empirical index transported but did not equalize actual move changes.
FP-off is a comparator, not ground truth. The model omits interacting
changes to the tree, substitute moves and earlier iterations. Measure
policy-level effects at intermediate depth 2–5 margins before trusting
this allocation. No playing-strength claim or adoption.

Local evidence in build/futility-curves-20261218/ includes census.py,
fit.py, uncertainty.py, check.py, plot.py, efficiency.png, errors.csv,
curves.csv, intervals.csv, sweep.py, summary.csv, audit.log, offcheck.py,
off.log, per-root records and SHA256SUMS.

## Proposed fallback — calibrate one remaining depth at a time

If a joint model cannot reliably distribute risk across futility depths,
start with forward futility disabled at every depth. Enable it only at
remaining depth 1, fit the margin response against the disabled control,
and verify the selected setting in a match against that control. Freeze
the accepted setting for the next step.

For each remaining depth d from 2 through 5, use the accepted policy through
d−1 as the control. Keep those margins fixed in both engines. Enable only
the new depth d in the trial, leaving deeper levels disabled. Fit a new
model for this increment since earlier pruning changes the tree and the
value of the new cuts. Verify each increment in a match before carrying
it forward. Disabling a depth requires bypassing its gate. A zero margin
still prunes.

Open questions for discussion after the FP30 match include the objective
for each step, using root score MSE against FP off at equal completed depth,
and allowing the new margin to vary continuously with actual ply from root.
This is a proposal only. No follow-up searches or matches are scheduled.

## FP30 timed rejection and equal-depth score error

On 2026-12-18, [30,0,0,0,0] vs [0,51,174,501,752] with g4-1450-900-12
at 10+0.1, two concurrent games, 24 MiB, TB off, seed 1552345153,
finished after 5:57:29. Normalized SPRT [0,2], alpha=beta=.05, accepted
H0 at LLR -2.95. FP30 scored 220 wins, 633 losses and 577 draws in 715
pairs, 35.56%, -103.28 +/- 13.07 Elo. All PGN terminations were normal.
Autosave and PGN agree. Reject FP30 and retain original settings.

On each opening's first search, FP30 averaged 9.313 reported plies versus
8.717. It reached deeper on 396 openings, equal on 302 and shallower on 17.
The additional depth did not compensate for pruning at this time control.

Retrospective check on the 296 complete reserved histories, excluding seven
with a mate score in any lane. Against FP off at depth 10, original,
FP42, FP30 and FP18 had MSE 791, 1737, 1721 and 1733 squared native units.
FP30/original MSE ratio 2.18 (paired whole-root bootstrap 95% 1.13–4.12).
Absolute error medians were 6, 9, 9 and 10. Similar error across the three
trials motivates isolating depths 2–5. It does not identify a causal depth.
Use score MSE as a candidate diagnostic alongside independent damage grades.
No follow-up launched.

Evidence in ~/fastchess/sprt-runs/g4-fp30-vs-original-20261218/ and
build/futility-curves-20261218/closeout.py.

## Stage 1 — depth 1 only, 2026-12-18

Use all 2,000 development histories, leaving the frozen 1,200 validation
roots untouched. Reuse the checksummed FP-off depth-10 baseline records
and probe with g4-1450-900-12, 24 MiB and a 10M ceiling. Reproduce control
results on the first six and every hundredth root. Set maximum FP depth
to 1, sweep 0,10,20,30,40,50,75,100,150,200, and reject any cuts at
depths 2–5. Add FP off at depth 9 as a separate depth-value comparator.
All differences are trial minus FP-off depth 10 from the mover's view.

Report completed pairs and common roots, aggregate and median work saved,
native score MSE and MAE excluding mate scores, and changed moves. Grade
distinct moves from the original history with Stockfish 16 at 200k and 1M
nodes each. Damage at each budget is mean squared negative cp difference
over all comparable roots including zero for unchanged moves and gains.
Exclude mate-valued pairs from the corresponding cp mean. Record gains,
mates, unstable comparisons and confirmed losses at 25/50/100/200 cp
(requiring both grades). Use paired whole-root bootstrap intervals with
5,000 draws and monotone piecewise cubic interpolation between observed
points without enforcing global monotonicity. Zero observed events give
degenerate bootstrap intervals and require a separate upper bound.

Local run build/futility-depth1-2000-20261218/ checkpoints each root under
records/. Follow run.log and analysis.log. Verify SHA256SUMS before recovery.
Check locks, respect STOP, and start launch.sh before finish.sh on resume.
The analysis uses the isolated scipy/matplotlib environment in the adjacent
futility-curves-20261218/lib. No validation, match or adoption scheduled.

### Depth-1 development closeout

All 2,000 records and analysis checksums verified. The 1,975 roots with
complete searches across all settings supplied 1,930 non-mate score pairs.
Gains and losses compare the trial against FP-off depth 10 at both Stockfish
budgets. The off9 trial measures one less ply with FP off.

| Trial | Saved % | Score MSE | Move changes | Gains | Losses | 1M damage (cp²) |
|---|---:|---:|---:|---:|---:|---:|
| off9 | 54.59 | 1267 | 300 | 34 | 75 | 975 |
| 0 | 16.87 | 543 | 359 | 42 | 64 | 4544 |
| 10 | 15.70 | 455 | 370 | 40 | 64 | 4761 |
| 20 | 14.98 | 436 | 328 | 37 | 54 | 4700 |
| 30 | 14.91 | 430 | 297 | 44 | 53 | 4698 |
| 40 | 15.04 | 374 | 283 | 36 | 49 | 4625 |
| 50 | 14.06 | 362 | 244 | 30 | 44 | 4506 |
| 75 | 13.22 | 260 | 193 | 25 | 38 | 4480 |
| 100 | 12.82 | 196 | 138 | 21 | 26 | 246 |
| 150 | 11.52 | 127 | 61 | 9 | 13 | 78 |
| 200 | 10.88 | 64 | 27 | 5 | 4 | 13 |

Endgame-0198 contributed 93.34% of margin zero's 1M squared damage.
Stockfish valued c2d3 and b5c6 at +671/+618 cp at 200k and +3542/+653
at 1M. Both moves scored highly. Report raw metric alongside damage in
outcome space or a capped sensitivity analysis. See sensitivity.py and
sensitivity.log. Relative to zero, margin 200 gave up 5.98 percentage
points of node savings (paired bootstrap 95% 4.43–7.57), reducing confirmed
loss incidence by 3.04 points (2.28–3.85). Consider 100 and 200 on held-out
roots. No validation, match or adoption yet.

## Depth-1 extension and frozen validation procedure

Use python-chess's sf16 WDL model at the root board ply with mover scores.
Expected points are win probability plus half draw probability. Map mate
to 1 or 0 by sign. At each budget compute the mean squared negative part
of 100 times the change in expected points (trial minus FP-off depth 10).
Same moves and improvements contribute zero. This is a bounded proxy
in squared percentage points, sensitive to the WDL calibration. Keep
original cp grades and native score MSE. The two winning moves at
endgame-0198 now give identical expected points at 1M. On the original
1,975 common roots, 1M damage was 16.96 at zero, 0.65 at 200, and 15.81
for FP off at depth 9. These figures are distinct from squared cp.

Extend the same depth-1-only development sweep to 250,300,400,500.
Reuse checksummed measurements and grade missing distinct moves. Freeze
the following heuristic before validation. On common complete development
roots maximize the fraction of off9 node savings minus the mean of the
200k and 1M damage ratios to off9 (normalize separately per budget).
Break ties in ascending margin order. Off9 is a scale, not a measured
exchange rate between depth and damage. Show half and double weights
and resample whole roots 5,000 times for selection sensitivity.

Persist the primary choice before opening the 1,200 validation histories.
Compare it, zero and 200 (deduplicated) against FP off at depth 10.
No retuning on validation or automatic match. Scripts and run evidence
in build/futility-depth1-extended-20261218/. Follow run.log. Check lock,
STOP and SHA256SUMS before restarting launch.sh. Per-root records are
atomic. Outputs are rescored.csv, development.csv, selection.json and
validation.csv. Preview files exercise analysis on partial data only.

### Depth-1 extension and validation closeout

All 2,000 development and 1,200 validation records passed the contract,
cut-counter and grade checks. On 1,974 common development roots, the
frozen heuristic selected 250 under half, standard and double damage
weights. It won 84.88% of standard-weight bootstrap draws. Margins
200/250/300/400/500 saved 11.02/10.58/10.28/9.47/8.82% respectively.
At 250 there were three confirmed gains and one confirmed loss.

| Margin | Validation node savings (95%) | Native score MSE | Changed moves | Gains | Losses | 1M squared damage |
|---|---|---:|---:|---:|---:|---:|
| 0 | 18.02% (16.31–19.69) | 337.79 | 177 | 27 | 19 | 4.9303 |
| 200 | 11.66% (11.08–12.26) | 32.66 | 12 | 1 | 1 | 1.8432 |
| 250 | 10.95% (10.56–11.34) | 19.20 | 6 | 0 | 0 | 0.000020 |

There were 1,151 common depth-10 pairs including 400 opening, 397
middlegame and 354 endgame roots. The score MSE used 1,112 finite pairs.
At 250 three changes stayed within 25 cp, one was unstable, and both
mate comparisons retained winning mates. Zero confirmed losses gives
a two-sided Wilson 95% upper endpoint of 0.33%. The additional saving
from 200 was 0.71 percentage points (paired bootstrap 0.27–1.21).
The damage difference relies on sparse events. Margin 250 is the
selected depth-1-only candidate for timed testing against FP off.
No match started and no default changed. See validation.csv, selection.json,
audit.py and audit.log in the extension directory.

### D1 match and D2 screening, 2026-12-19

At 10+0.1, D1=250 alone scored 556 wins, 455 losses and 669 draws
against FP off (+20.91 ±12.24 Elo). Normalized [0,2] SPRT reached the
840-pair cap at LLR +0.76, short of either decision. Evidence lives in
~/fastchess/sprt-runs/g4-fp1-250-vs-off-20261219/. Retain D1=250 as an
experimental control. The match does not establish an optimum.

In build/futility-depth2-20261219/ the fixed-depth heuristic selected
D2=400 on 1,980 common development roots. On 1,156 common validation
roots D2=250 saved 20.70% versus 17.79% for 400. Paired difference
+2.91 percentage points (95% interval +1.61 to +4.24). The utility
difference +0.196 (−0.151 to +0.654) leaves the ranking uncertain.
The validation preference for 250 is exploratory.

### Does cheaper search buy useful depth?

The old rule divided savings by the cost saved dropping from depth 10
to 9 and compared this fraction to normalized squared downside. It
assumes a linear exchange rate. A saved node only helps the completed
move here if the engine finishes a useful iteration. An extra ply can
also make a move worse. Estimate these effects directly before a match.

Run directory in the main checkout is build/futility-depth-benefit-20261219/.
Keep g4-1450-900-12 and the frozen D1 match objects. Use D1=250 alone
as reference R and add D2=51, 250 or 400 for candidate C. D3–5 stay off.
On each full-history root use fresh searches at 200k, 500k and 1M nodes.
The previous development medians at depths 9 and 10 were 392k and 850k.
Count only completed iterations, including interrupted work in the budget.
This omits partial-root choices used in timed play.

Trace R from depth 8 through 12 to measure successive node growth,
move changes and signed quality gains. Extend to the deepest observed
candidate depth when necessary, capped at 10M nodes. Keep short cases
in direct comparisons and report coverage for each paired estimate.
Measure actual frequencies of deeper, equal and shallower searches.

For each root and budget let r and c be the completed reference and
candidate depths. Q is Stockfish 16 expected score for the mover in
percentage points, using sf16 WDL at the game ply. Grade distinct moves
at 200k and 1M restricted nodes separately, reusing verified scores.

- Depth contribution B = Q(R at c) − Q(R at r).
- Equal-depth pruning cost D = Q(R at c) − Q(C at c).
- Direct net gain G = Q(C at c) − Q(R at r) = B − D.

Use the actual depth change on each root. A population-average ply value
can mislead if extra depth concentrates on easy positions. Signed cost
allows incidental improvements. Report downside squared separately,
giving improvements zero damage. Never subtract squared damage from
linear gains. The identity checks accounting, and cannot independently
validate the model. Compare a prediction from development depth curves
with direct gains on the second sample. Both sets were previously used
for D2 screening (2,000 and 1,200 roots). They provide a replication
check with limited independence. Use paired root bootstrap intervals,
inspect phase effects and retain both judge budgets. A timed match
remains the strength test. No match or default change is implied.

Follow run.log. To pause, create STOP and allow active roots to finish.
After checking the lock, hashes and cause of any interruption, clear
STOP and relaunch launch.sh from the same directory. Completed root files
are atomic and checked against receipt.json on resume.

### Comparing model families across D1 and D2 (2026-12-19 runs)

Use a common functional form as a hypothesis. Refit its coefficients
for the net, active shallower margins, remaining depth and search regime.
D1 compares enabling only D1 against FP off. D2 compares adding D2 to
D1=250 against D1=250 alone. Neither comparison estimates the effect
of changing one margin in the full five-depth table.

Both runs completed 2,000 development and 1,200 validation roots, with
identical root sets across experiments. Fit development means only.
Validation has already informed these comparisons. It is not a fresh
test of a family chosen here. Each root has equal weight and each of
200k, 500k and 1M Chilo nodes has weight 1/3 within a root. Report
Stockfish 1M below and repeat at 200k as a sensitivity check. All quality
numbers are mover expected-score percentage points, never Elo.
For each cost require the reference at the candidate depth at all three
budgets. Direct comparisons retain every root. Fit depth value on
available adjacent pairs, which decline from 1,993 to 1,625 D1 and
1,994 to 1,683 D2 development roots across 8→9 through 11→12.

#### Observed effects

Each cell gives development / validation. Delta is additional completed
plies. Downside is mean max(D,0), using the signed equal-depth cost D
defined above. It is linear in loss magnitude. The previous squared
downside remains a tail diagnostic. Net is direct equal-budget G.

| Experiment | Margin | Delta | Downside | Net |
|---|---:|---:|---:|---:|
| D1 | 0 | .256 / .237 | .500 / .286 | −.102 / +.125 |
| D1 | 100 | .193 / .186 | .091 / .105 | +.059 / +.065 |
| D1 | 150 | .162 / .157 | .061 / .040 | +.052 / +.033 |
| D1 | 200 | .158 / .150 | .025 / .014 | +.048 / +.053 |
| D1 | 250 | .145 / .146 | .012 / .002 | +.052 / +.061 |
| D1 | 300 | .136 / .140 | .012 / .000 | +.038 / +.039 |
| D1 | 500 | .110 / .115 | .000 / .000 | +.032 / +.039 |
| D2 | 51 | .396 / .392 | .437 / .325 | +.020 / +.099 |
| D2 | 250 | .219 / .252 | .310 / .139 | +.057 / +.139 |
| D2 | 400 | .190 / .212 | .228 / .095 | +.092 / +.093 |

#### Same formulas, separate calibrations

For each adjacent depth d from 8 to 11, fit the observed improvement
to V(d+1) − V(d). The linear model has constant slope v. The log model
has V(d) = k ln(d) plus an arbitrary constant. Fit margin curves by
least squares on the measured means with nonnegative amplitudes and
400 logarithmically spaced decay scales from 5 to 3,000.

| Quantity | D1 vs off | D2 vs D1=250 |
|---|---:|---:|
| Linear v | 0.23583 | 0.23190 |
| Log k | 2.34464 | 2.32614 |
| Additional depth H(m) | 0.25167 / (1 + m/338.99) | 0.47948 / (1 + m/234.44) |
| Mean downside L(m) | 0.49865 exp(−m/63.98) | 0.48129 exp(−m/548.36) |

Validation RMSE on the measured means, lower is better within each
quantity. A first-principles check uses the earlier depth-10 sweep.
Let S(m) be the fraction of total reference nodes saved and b the
reference ratio of total nodes at depth 10 to depth 9. Both come from
the common development sample of that sweep. Then H = −ln(1−S)/ln(b)
predicts average additional depth without fitting to depth gains.

| Quantity | Family | D1 RMSE | D2 RMSE |
|---|---|---:|---:|
| Additional plies | Node ratio | .00555 | .02189 |
| Additional plies | Hyperbolic | .01124 | .02302 |
| Additional plies | Exponential | .01431 | .02517 |
| Value of a ply | Linear | .10971 | .08946 |
| Value of a ply | Logarithmic | .09552 | .07806 |
| Mean downside | Hyperbolic | .08402 | .14020 |
| Mean downside | Exponential | .08044 | .14035 |

The node ratio works well in both experiments. Compare it again at
later depths before relying on it. The logarithmic value and hyperbolic
depth curves beat their fitted alternatives by point estimate at 1M.
Paired bootstrap intervals for the RMSE differences between the fitted
families include zero in both experiments. At 200k the D2 linear value
slightly beats log. D2 has only three margins for two-parameter curves.
The shape of the damage curve remains unresolved. D2 downside is
overestimated on validation at all three margins by the exponential fit.

#### Optimization and interpretation

To reproduce the first D1 analysis, maximize U = v H(m) − L(m) on
integer margins inside measured support and include disabled at zero.
This is a conservative preference, since it discards favorable
equal-depth changes while retaining the unfavorable ones.

- D1 peaks at 330 with U=.02720, compared with .02414 at 250.
  The central 95% of 3,000 root bootstrap optima spans 233–465.
  Exponential depth gives 312. The 200k judge gives 362 and 340.
  The signed exponential cost fit hits its minimum scale of 5 and
  suggests 27 inside the unmeasured gap between 0 and 100. Do not
  interpret 27 as an identified optimum. Retain 250 as the D2 control.
- D2 gives U=−.347, −.251 and −.191 at 51, 250 and 400. Disabling D2
  wins every bootstrap refit of this conservative model on [51,400].
  This says nothing about unmeasured margins outside that range.
  Using signed exponential cost instead gives a maximum at the upper
  boundary 400 (+.014). About 36% of those refits prefer D2 disabled.
  The signed argmax spans the full tested range among enabled refits.

The distinction matters in practice. For D2=250 on validation, average
equal-depth losses of .139 and improvements of .188 give signed cost
−.048. The observed depth contribution is +.091 and direct net is
+.139 (95% root bootstrap +.030 to +.267). Subtracting downside alone
from the same depth contribution gives −.048. Thus a reversal is possible
even with perfect depth measurement. The direct validation advantage
of 250 over 400 is only +.046 (earlier paired interval −.044 to +.144).
Development preferred 400. No optimal margin or timed gain follows.

For subsequent depths keep the node-ratio and fitted depth checks,
report gains and losses separately, and test signed net predictions
against direct equal-budget changes. Treat the downside penalty as a
risk preference. Test sensitivity to it separately from predictive
accuracy. The next useful evidence would include more D2 margins
between 51 and 250 and above 400, then an independent check before
adoption. No extra searches, games or settings changes in this analysis.

Reproduce from the main checkout with the script on this topic branch.
The script checks receipt digests and root IDs, resamples entire roots
jointly across margins and budgets, and independently resamples the two
samples for the RMSE comparison. The validation bootstrap uses seed
20261220, so interval endpoints vary slightly from the earlier reports.

```sh
OPENBLAS_NUM_THREADS=1 .venv/bin/python .worktrees/futility-root-distance/experiments/compare_futility_models.py build
```

Inputs under build/ are futility-d1-depth-benefit-20261219 and
futility-depth-benefit-20261219 plus the development CSVs from
futility-depth1-extended-20261218 and futility-depth2-20261219.

### Systematic cost and variation across roots — 2026-12-19

A fixed-depth move change can help or hurt. Different ordering,
reductions and TT entries can change the searched tree even with the
same completed depth. The searches are deterministic. Randomness in
this analysis comes primarily from which roots we sample. Neither the
sign of an individual observation nor the variance across roots tells
us which changes were accidental. The Stockfish score is an estimate.

For each margin m and root, at the candidate's completed depth c, use
X = Q(reference at c) − Q(candidate at c). Positive X means the
candidate lost expected score. Write X = μ(m) + ε, where μ is the
population mean and E[ε] = 0 by definition. Include unchanged moves at
zero. Average the three budgets equally within each root. Keep the two
judge budgets separate. Use the same complete pairs for both directions.

| D2 margin | Mean X, development | Mean X, validation | Mean X abs(X), development | Mean X abs(X), validation |
|---|---:|---:|---:|---:|
| 51 | +0.151 | +0.067 | +5.573 | +3.554 |
| 250 | +0.072 | −0.048 | +3.958 | −1.857 |
| 400 | +0.007 | −0.063 | +2.487 | −2.099 |

These are the three prior D2 lanes against D1=250, judged at 1M.
Both samples order their mean costs the same way, but the sign reverses
at 250 and 400. Approximate 95% normal half-widths for the validation
means are 0.168, 0.097 and 0.093 respectively, using root averages.
The signed quadratic half-widths are 6.60, 3.67 and 3.37. The estimates
are too noisy to infer a systematic improvement from negative costs.

#### Proposed analysis for the expanded sweep

1. **Predict mean strength with signed cost.** Keep negative observations
   when fitting. Test μ(m) = a exp(−m/b), a ≥ 0 and b > 0, against
   the same family allowing either sign for a, the hyperbolic alternative
   and a zero-cost benchmark. A free amplitude alone cannot cross zero.
   Check residuals against observed signed means and a flexible curve
   that allows a crossing. Nonnegative mean cost is a hypothesis.
   Squared residuals (X − fitted μ)² are valid for estimating a signed
   mean. Squaring X before fitting would estimate something different.
2. **Track dispersion separately.** E[X²] = μ² + Var(X). A large second
   moment can reflect offsetting gains and losses. Report mean positive
   loss, mean improvement, standard deviation, and frequency of losses
   of at least 25 cp confirmed at both judge budgets. Compute dispersion
   separately by budget. For uncertainty of the combined mean resample
   whole roots with all budgets and margins attached.
3. **Check sensitivity to large errors.** Mean X abs(X) retains the sign
   and weights large swings more strongly. Symmetry around zero makes
   it vanish, but zero mean alone does not. Its units are squared score
   points. Keep it as a diagnostic alongside squared downside. Adding
   either directly to a linear depth benefit would mix units.
4. **Optimize and check predictions.** Retain the common families for
   D1 and D2 with separately fitted coefficients. Test the node-ratio
   depth estimate and the hyperbolic depth curve. Compare constant
   marginal ply value with log value. Predict expected gain from depth
   minus signed mean cost and include D2 disabled at zero. Compare with
   measured direct equal-budget gain, including a separate check by
   budget and phase. A measured same-root decomposition is an accounting
   identity. Evaluate predictive performance with development-fitted
   parameters. Rank models by prediction error and stability across
   depths, not by whether they pick a preferred margin.
5. Freeze the development choice before inspecting expanded validation.
   Repeat fitting and maximization inside paired root bootstrap draws.
   Report the share preferring disabled, boundary solutions and the
   near-optimal range. These same roots have already informed the model
   proposals, so use fresh evidence for independent confirmation.

#### Overnight D2 measurements

Started at 23:28:49 CET on December 19 in the main checkout under
build/futility-d2-17-20261219/. Receipt SHA-256
`c2a6b55e66c189f7e9edf62651874ad0ca225bcd90787537a2b020a4df41fff2`.
Keep g4-1450-900-12, D1=250 and D3–5 disabled. D2 disabled is the
control. D2=0 is an active pruning setting. Reuse 51, 250 and 400
from the earlier depth-benefit run and measure 0, 25, 75, 100, 125,
150, 175, 200, 300, 350, 500, 650, 800 and 1000. This adds 134,400
candidate searches over 2,000 development and 1,200 validation roots
at 200k, 500k and 1M nodes. Extend the reference trace when needed
within its 10M cap. Reuse compatible scores and grade missing distinct
moves with Stockfish 16 at 200k and 1M. The smoke replay reproduced
control and margin 250 at all three budgets on endgame-0215.

Six workers share CPUs 0–5. The detached launcher proceeds through
both stages and then generates both reports. It checkpoints per root,
checks input hashes and receipts, and retries up to twice after errors.
Monitor run.log. Create STOP to pause after active roots finish. Check
launcher.lock, lock, logs and SHA256SUMS before recovery. After resolving
any failure and clearing an intentional STOP, run from that directory
with `nohup setsid ./launch.sh </dev/null >>run.log 2>&1 &`. A successful
run ends with results.sha256 and a completion line. Model selection and
timed matches are separate from this measurement run.

### Conditional local alpha raises by gap, 2026-12-19

Use the earlier FP-off final iteration at search depth 10. For each
remaining depth d, measure the fraction of visits with final score
above alpha among visits in a band of x = alpha − static evaluation.
The denominator covers the stated band only. Repeated visits count.
Of 16,932,188 visits across 94 completed roots, exclude 256,725
mate-window visits and 2,384,826 remaining visits with x < 0, leaving
14,290,637 visits eligible for some nonnegative margin.

| Gap, inclusive | D1 % | D2 % | D3 % | D4 % | D5 % |
|---|---:|---:|---:|---:|---:|
| 0–24 | 2.1793 | 1.9025 | 1.1222 | 1.3365 | 1.0650 |
| 25–49 | 1.1124 | 1.2359 | 0.8478 | 0.9202 | 0.7726 |
| 50–74 | 0.6000 | 0.8062 | 0.6108 | 0.7564 | 0.6261 |
| 75–99 | 0.3554 | 0.6172 | 0.4694 | 0.6668 | 0.5320 |
| 100–124 | 0.2319 | 0.4674 | 0.4335 | 0.6308 | 0.4046 |
| 200–299 | 0.0156 | 0.1608 | 0.1100 | 0.1139 | 0.1288 |
| 300–399 | 0.0035 | 0.0847 | 0.0541 | 0.0874 | 0.1354 |
| 400–499 | 0.0015 | 0.0462 | 0.0419 | 0.0558 | 0.0731 |

D1 drops fastest. For x in 200–299, D1 has 94 raises from 35 roots
and D2 has 397 from 71. Pointwise 95% root bootstrap intervals are
0.0092–0.0234% and 0.1294–0.1937% respectively. D5 has just 19
raises from 13 roots at 300–399 and 7 from 7 at 400–499. The apparent
increase at 300–399 could be sampling variation. These are local
outcomes on the FP-off tree. They do not measure root loss, the full
evaluation-error distribution or the incremental D2 effect with D1 on.

From the main checkout, with OPENBLAS_NUM_THREADS=1, run

```sh
.venv/bin/python .worktrees/futility-root-distance/experiments/conditional_futility.py build/futility-local-risk-100-20261217 build/futility-conditional-20261219
```

The script verifies the raw hashes and cumulative counts through 1000.
conditional.csv gives 25- and 100-unit bands for finite and all windows,
plus a final x >= 1000 bin. Intervals use 5,000 whole-root bootstrap
draws with seed 20261220. Empty intervals mark degenerate counts, including
zero events. counts.npz stores finite counts separately per root, depth
and integer gap, pooling x >= 1000. Split by root before any later fit.

### Fitting the local conditional risk curves

In the frozen search, a cut undoes the tentative quiet move and
continues the move loop without scoring its child. A searched eligible
D1 move cannot give check, so its child depth is zero and enters QS.
See build/futility-local-risk-100-20261217/instrumented_search.inc lines
1203–1211, 1397–1424 and 1466–1469. An error here means that a skipped
move would have raised the current alpha in the FP-off traversal. This
is a binary threshold observation. It measures neither the magnitude of
the score miss nor agreement with a deeper search.

At margin 250, 51 of 6,036,600 finite-window D1 cuts would have raised
alpha (0.000845%, 95% root bootstrap 0.000498–0.001288%, 24 roots with
events). This includes gaps >=1000. The narrow band 250–274 alone has
14 raises in 151,241 visits (0.00926%). Cumulative risk is lower because
most cuts are much farther from alpha.

Fit p(x,d) on integer gaps 0–999 (10,349,862 visits, 31,646 raises).
The pooled overflow bin has no exact x and is omitted from fitting and
scoring. Fit rare-event Poisson counts with exposure equal to visits,
then compare Bernoulli log loss on held-out visits. Use five folds split
by whole root within phase. Each root is predicted once. Grouping by
depth restricts only the power, with separate amplitudes and scales.
The intervals below resample the 94 held-out root contributions 5,000
times with predictions fixed. They omit variation from refitting and
fold choice. The sample has already informed the choice of families.

| Family | Shape | Total log loss saved vs exponential (nats) |
|---|---|---:|
| Gaussian tail | fixed | −1787.0 |
| Exponential | fixed | 0 |
| Student t tail, 2 degrees of freedom | fixed | +139.7 |
| Stretched exponential | independent | +362.2 |
| Lomax | shared | +374.1 |
| Lomax | D1 separate, D2–5 shared | +400.9 |
| Lomax | independent | +409.2 |

The independent Lomax fit beats exponential by 409 nats (212–633).
Its lead over stretched exponential is 47 (−8 to 106) and over split
Lomax is 8 (−11 to 27). Evidence for extra shape parameters is weak.
Most of the gain comes from D1 and D2. Retain the split Lomax curve
as a compact working hypothesis. For p = A (1 + x/b)^(-k), the full
sample refit gives the following parameters.

| Remaining depth | A (%) | b | k |
|---|---:|---:|---:|
| 1 | 2.912 | 293.3 | 8.142 |
| 2 | 2.203 | 182.4 | 3.144 |
| 3 | 1.384 | 200.6 | 3.144 |
| 4 | 1.629 | 210.3 | 3.144 |
| 5 | 1.222 | 254.4 | 3.144 |

D1 falls steeply, but retains rare distant raises. Across held-out
D1 gaps 250–499 the split curve predicts 74.8 raises vs 44 observed,
while at 500–999 it predicts 4.94 vs 7 (exponential predicts 0.10).
Use measured counts for local calibration where possible. These fits
do not establish a distribution of latent evaluation errors or an
optimal margin. To investigate horizon instability, select D1 visits
independently of the observed raise, then compare the move against the
same parent threshold with QS and extra full plies. Count reversals in
both directions with fresh state. Such a replay has not been run.

From the main checkout, after generating counts.npz, run

```sh
OPENBLAS_NUM_THREADS=1 .venv/bin/python .worktrees/futility-root-distance/experiments/fit_local_risk.py build/futility-conditional-20261219
```

The output directory contains folds.csv, parameters.csv, scores.csv,
comparisons.csv and oof.csv (held-out counts by gap band).

### D1 horizon reliability replay, 2026-12-20

Started 00:00 CET, in build/futility-qs-reliability-20261219/ (directory
named during preparation). Use all 8,573,701 finite D1 visits with x >= 0
on the same 94 completed FP-off trees. Exclude no visits by observed
outcome. For every visit preserve the original alpha-raise decision and
compare with fresh QS and 1, 2 and 3 extra nominal full plies before QS.
A nonchecking quiet move at D1 reaches depth zero. The original child
may have used a horizon TT cutoff. An original/fresh disagreement is a
search-state sensitivity check. Compare fresh QS against deeper fresh
calls to isolate the effect of added depth more closely.

The diagnostic re-enters alphaBeta on a copy of the child at the same
ply and original null window. Keep the child NNUE frame, draw history,
null depth, search parameters and FP-off policy. Clear killers/history,
isolate each TT generation, use separate PV buffers and disable collection
during replay. Each root must reproduce the archived baseline and the
entire ordered observation stream byte for byte. The original decision
bit must also agree with the corresponding finite eligible observation.
No rescaling or fresh root iteration is involved. Deeper searches can
still make mistakes, and alpha is held fixed even when a deeper parent
might choose a different threshold.

Record raw visit arrays x, actual ply and mask. Bits 0 to 4 indicate
original, fresh QS, then 1–3 extra plies respectively. transitions.csv
contains counts by band and cumulative margin. intervals.csv includes
disappearances per initial raise, emergences per initial failure,
overall disagreement and later raise rate. Use 5,000 paired whole-root
bootstrap resamples, leaving intervals blank at degenerate boundaries.
Report margin 250 separately. A newly emerging raise is a potential
opportunity at greater depth, not an error against the original D1
search or evidence that the game move would change.

The two lower-priority workers share CPUs 4 and 5 with D2. Verify
run.log and results.sha256 on completion. To pause, create STOP. To
resume after the current workers have drained and locks released, check
SHA256SUMS, resolve failures, clear STOP and run
`nohup setsid ./launch.sh </dev/null >>run.log 2>&1 &` in the same folder.
The scripts in experiments/qs-reliability/ are copies for reproducibility.
For a new replay, copy them to a new sibling of the frozen local-risk
run directory and execute setup.py there before launching. The original
frozen objects, weights and full-history records are required.

#### D1 replay results, 2026-12-20 00:12:55 CET

All 94 baseline and stream checks passed. Both SHA256SUMS and
results.sha256 verified. Over all 8,573,701 nonnegative finite D1 gaps,
8,285 of 18,041 original raises disappeared at +3 (45.92%, root
bootstrap 43.31–48.47%). Another 61,530 failures became raises.

Restricting to x >= 250 gives 6,036,600 visits. The original had 51
raises. Every comparison below uses that same original as its reference.

| Child search | Raises | Retained | Lost | New |
|---|---:|---:|---:|---:|
| Fresh QS | 32 | 29 | 22 | 3 |
| +1 | 1,877 | 34 | 17 | 1,843 |
| +2 | 2,462 | 36 | 15 | 2,426 |
| +3 | 3,946 | 37 | 14 | 3,909 |

At +3 the raise rate is 0.06537% (0.05186–0.07984%). Of the original
raises 27.45% disappear (12.12–43.75%). Of 32 fresh QS raises 25 survive.
Of the 3,909 newly emerging raises, 1,708 visits across 79 roots fail
both QS tests and raise at all three deeper horizons (mask 28).
Conversely, 1,539 fail both QS tests and the first two deeper searches
before raising at +3 (mask 16). Thus +3 is still a moving horizon.

Holding alpha fixed while deepening one child is asymmetric. It identifies
depth sensitivity and cannot assign the extra raises to the marginal cost
of FP. An unpruned D1 would also miss the 3,909. Use original D1 raises
for the local omission model. For horizon effects, also search competing
moves at matched deeper depth and check whether the parent choice changes.

### D1 parent comparison — 2026-12-20

The original non-PV search tests whether any move clears alpha. A move
can rank first among siblings yet fail this test. Conversely several
moves may clear alpha. To distinguish these cases replay all legal moves
from the same parent with the same nominal depth, scoring each independently
in a fresh full window. This estimates local opportunity cost. It does
not reconstruct the actual first cutoff of a warm null-window search.

Use the 94 FP-off roots and the archived D1 masks. First map every
finite visit with x >= 0 to a parent invocation and move index. Include
only parents where the baseline actually reached an eligible move.
Repeated visits count. Draw a reproducible 1/300 Bernoulli sample of
parent invocations independently of outcomes. For D1=250 condition on
x >= 250. Separately target all 51 original raises and a Bernoulli 10%
sample of 3,909 original failures that raised at +3. These diagnostic
samples count moves, may overlap the random sample and are never added
to its denominator. They represent different conditional populations.

Replay selected parents on a second pass. Require the exact archived
observation bytes and baseline both times, plus identical parent/move
mapping. Use the recorded move order, parent ply, draw history and
NNUE weights. Isolate TT generations and clear heuristics for each move
and horizon. Use FP off, full PV windows and normal safe check extensions
at nominal parent depths 1 through 4. Thus a nonchecking D1 child enters
QS. The prior null-window replay and this new full-window search can
disagree because of search context. Verify the legal sets independently
with python-chess. Simulate the cut by removing every non-first quiet
nonchecking move when the recorded gap reaches the tested margin.
Keep the original alpha fixed only for the threshold comparison.

- Rank change counts a shallow winner as inferior only if its deeper
  score is strictly below the best. Tie breaking uses original order.
- Best removed means every deeper maximizer is excluded.
- Cost direction compares the best allowed shallow choice and unrestricted
  shallow choice using their scores at the same deeper horizon.
- Cutoff lost means the best deeper score exceeds original alpha and
  every allowed alternative fails to exceed it. This is a separate
  question from which move ranks first.
- Percentile intervals resample 94 whole roots 5,000 times. These measure
  sample uncertainty, not the reliability of the deeper judge.

Evidence is under build/futility-d1-parent-20261220/. Run analyze.py after
launch.sh finishes. Source copies are in experiments/d1-parent/. For
reproduction use a new sibling of the frozen local-risk and QS replay
directories, run setup.py, then launch.sh, then analyze.py with project
Python. The frozen launcher initially reports zero saved roots because
its pre-count checks an old NPZ suffix. It still verifies and reuses
completed JSON files when their tasks are reached. The topic script
corrects this display issue for new runs. Use the original frozen script
to resume the measured run with the same receipt.

#### Parent comparison results

Verified all 94 roots and 8,573,701 visits. There were 759,472 eligible
parent invocations, including 579,753 at x >= 250. Across the random and
targeted groups, 2,959 selected parents had 46,269 legal moves. All four
horizons completed with matching legal sets. See records/, results.sha256
and summary.csv. The population estimates below use only the 1,946 random
parents at x >= 250 (90 roots) out of 2,540 random parents overall.

| Extra plies | Shallow choice inferior | All best removed | Worse / better shallow choice after filtering | Lost alpha test |
|---:|---:|---:|---:|---:|
| 1 | 381 | 719 | 548 / 79 | 1 |
| 2 | 479 | 686 | 481 / 127 | 3 |
| 3 | 545 | 735 | 479 / 135 | 5 |

At +3 the unfiltered shallow winner was inferior in 28.01% (25.43–30.70%).
The mask made the shallow choice worse in 24.61%, better in 6.94% and
equal in 68.45%. It corrected 77 inferior choices to best and displaced
347 best choices with inferior ones. Of 735 losses of all best moves,
730 had no alpha raise even without the mask. Only 40 parents cleared
the threshold, and 35 still did with the mask. The remaining five are
0.257% of sampled parents (95% interval 0.049–0.529%). At the original
shallow horizon there were zero lost tests in this random sample, which
has insufficient power for the rare original events.

Among the 51 original raises, 39 target moves cleared alpha at +3 in
full-window replay and 37 ranked uniquely first. In 12 of the 39 a
retained alternative also cleared alpha. The target cleared alpha
without a retained substitute in 27, of which 26 ranked first. In two
additional parents a different omitted move cleared alpha while the
target failed. The earlier narrow replay's 37 surviving raises and the
37 full-window winners overlap in 31 cases. Among the 387 sampled
emerging raises, 204 tied or won outright and 205 cleared alpha without
a retained substitute.

Do not apply these parent rates as a multiplier on the per-move
curve. The denominators differ and visits cluster. Model the loss of
the last available cutoff at the parent, conditional on gap, then
measure root propagation separately. Full-window rankings at +3
cannot establish actual search damage from a D1 cut.
