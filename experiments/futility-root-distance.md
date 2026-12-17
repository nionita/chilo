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
The checker is an offline diagnostic. The selectable engine policy and live
data collection are subsequent experiment steps.
