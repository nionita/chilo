# Forward futility calibration and cutoff replay

Working protocol, 2026-12-20. Read alongside [the experiment log](futility-root-distance.md).
These are diagnostic hypotheses. A timed match against the actual incremental
control is the playing-strength test.

## Freeze the comparison

Pin the source, compiler, objects, net, net-specific piece values, hash,
search switches, active table, history, budgets, judge and seeds. Check
the actual pruning condition and score units after any engine change.
For incremental tuning at remaining depth d, hold already selected shallower
margins fixed, compare d disabled with d enabled, and disable deeper FP.
Margin zero enables pruning. Refit after changing the control or net.
The current D1 control has FP off. D2 has D1=250 only. The older 94-root
FP-off diagnostic below measures a common tree at D1–5, not these five
incremental trees.

Use phase-stratified full histories and disjoint games, opening groups and
root positions for development and confirmation. Replaying a known sample
is useful for comparison but cannot give fresh confirmation. Validate FEN,
draw state, baseline score, move, depth and node counts. Retain short roots
and report their counts. Bootstrap whole roots jointly across all margins,
budgets and depths. Treat repeated visits as correlated.

## Local decision and horizon

At a finite non-PV null window β = α + 1, set x = α − static evaluation
in native score units. During one invocation α stays fixed until cutoff.
For this flat gate x ≥ m removes all later quiet nonchecking moves together.
The first ordered move, checks and tactical moves remain. Any new exemptions
or dynamic margins require rechecking this grouping. The eligible population
is parent invocations that actually reached an eligible move in the control,
including repeated invocations. Distinguish remaining depth d from ply p.

On a frozen position and order, at extra horizon h let R_h indicate that
some retained move clears α at depth d+h. Let F_h indicate that any move
clears α. Test retained moves first and stop at the first successful one.
If none succeeds test omitted moves until success or exhaustion. Keep the
original window and mask at every horizon. Use independent fresh child
searches to avoid a sibling affecting another's TT or history. Then

    L_h = F_h (1 − R_h)
    lost cutoff at margin m = 1[x ≥ m] L_0

This is a paired counterfactual on a fixed tree. It deliberately omits
warm search interactions, changes of ordering, reductions of the candidate
move, and downstream changes of work. Compare F_0 to the recorded warm
decision as a diagnostic. At D1, nonchecking children reach QS. The pruned
move gets no QS call. The original D1 child may use a horizon TT cutoff.
A lost best move need not change the bound. At +3, 735 of 1,946 sampled
D1 parents lost all best moves, but just five lost the alpha test.

For each h = 1,2 condition on L_0 = 1 and partition the outcomes.

- Persistent loss if L_h = 1.
- Substitute if R_h = 1. The unmasked cutoff still exists.
- Vanished cutoff if F_h = 0. No move clears the threshold.

Also count L_0 = 0 and L_h = 1 separately as emerging losses. They are
not current-depth omissions. A change of category across horizons is a
sensitivity measure. A deeper search is not ground truth and a vanished
cutoff need not help the root.

## From local events to a model

Estimate P(L_0=1 | d,p,x) in gap bands. Use parent counts, not counts of
individual moves. Report numerator, denominator and contributing roots.
If enrichment is used, apply inverse inclusion weights before pooling.
Integrate conditional probabilities against the measured gap density.
For n eligible parents per root per gap unit and signed conditional root
cost W, the first-order approximation is

    D_d(m) ≈ Σ_p ∫[m,∞) n(d,p,x) P(L_0 | d,p,x) W(d,p,x) dx.

For a split model replace P W by Σ_j P(L_0 and category j | d,p,x) W_j
using one fixed extra horizon and the three disjoint categories above.
Do not multiply by another substitute probability. Conditional W already
includes the chance that the altered return reaches the root. The prior
bound-flip pilot reversed one completed return after its table updates.
It estimates sensitivity, not margin-specific signed expected damage.
Do not assume independent events, constant propagation, exponential
attenuation or additivity across depths. Compare this approximation to
direct root outcomes before using it.

Start with a common family and refit coefficients separately. The earlier
per-move fit A(1+x/b)^(-k) performed well against exponential on unseen
roots. Its split exponent (8.14 for D1, 3.14 for D2–5) is a hypothesis
for shape only. Never transfer its rates to parents. Compare simple
loss at all depths, separate horizon categories at D1 only, and separate
categories throughout. Hold out entire roots for prediction. Use loss
on held-out decisions, calibration at operational margins and predictive
error against direct root gains. Prefer fewer parameters if uncertainty
covers the difference. Sparse tails and zero events need explicit support.

## Search cost and strength

At matched completed depth measure S = 1 − Σ candidate nodes / Σ control
nodes on common roots. With b = Σ control nodes at depth t divided by
Σ at t−1, H = −ln(1−S)/ln(b) approximates extra completed plies when b>1.
Check against observed depth changes at identical node budgets, including
shallower results. Compare the hyperbolic H(m)=a/(1+m/b') and exponential
curves. Check constant marginal value against V(t)=k ln(t)+C on adjacent
depths. Depth 8–12 and budgets 200k, 500k, 1M were used here. Calibrate to
the target time control. The earlier node-ratio validation RMSE was
0.0056 plies for D1 and 0.0219 for D2, conditional on those samples.

Grade distinct moves at the root with the same restricted Stockfish 16
search, cleared 64 MiB hash, one thread, 200k and 1M separately. Use
sf16 WDL at game ply in mover expected-score percentage points Q.
For completed depths r of reference R and c of candidate C,

    B = Q(R_c) − Q(R_r)
    X = Q(R_c) − Q(C_c)
    G = Q(C_c) − Q(R_r) = B − X.

The identity checks accounting. Use direct G on every available pair.
For X and B require a reference at c and report coverage. Count unchanged
moves as zero. Estimate signed mean X, positive loss and improvement
separately. E[X²] = E[X]² + Var(X). Variance includes position heterogeneity.
Fit signed observations with squared residuals. Test nonnegative mean
damage against an unconstrained fit. Discarding gains is a risk preference.
Signed quadratic and squared downside are tail diagnostics in different
units. A nonnegative D1 downside fit peaked in utility near 330; it also
preferred D2 off despite positive direct D2 validation point estimates.

Predict U(m)=E[V(t+Δd)−V(t)]−D_d(m), retaining depth and root dependence
where supported. Include disabled at zero and limit interpolation to tested
support. Resample, refit and optimize in each bootstrap. Report disabled
frequency, endpoint selections and near-optimal range. Freeze the choice
before validation, then test in games. Search time, partial iterations
and between-move reuse can change the ranking.

## Five-depth pilot contract

Use the 94 complete full-history depth-10 FP-off roots of the 100-root
g4-1450-900-12 run, final iteration only, x ≥ 0. Within root and depth
stratify by original eligible cutoff yes/no and gap below/at-or-above
the diagnostic gaps [250,51,174,501,752]. Sample uniformly without
replacement up to 12 parents per cell, retaining cell sizes and sampling
weights. Compare h=0,1,2. Preserve normal check extensions, ply and draw
history. Verify original observation bytes on both passes. Run timing
checks across phases before the full sweep and keep the CPU allocation
shared with the ongoing D2 measurements.

### Reproduction of the five-depth replay

In the main checkout, the frozen run lives in
`build/futility-parent-five-20261220/`. Scripts are under
`experiments/parent-five/` on the topic branch. To repeat the diagnostic
copy the five files to a new directory beside the frozen local-risk run.
The generator verifies the original instrumented search, engine objects,
weights and histories and uses the original compiler arguments. Use the
original run directory for recovery. Never regenerate its binary in place.

From a new run directory with the original project environment:

```sh
export OPENBLAS_NUM_THREADS=1
python3 setup.py
../../.venv/bin/python -u run.py --pilot
nohup setsid ./launch.sh </dev/null >>run.log 2>&1 &
tail -f run.log
```

The launcher uses CPUs 4 and 5, nice 13 and the absolute project venv
on this host. Adapt these for other hosts. The pilot takes one root per
phase. The launcher checks prior records against receipt.json, processes
the largest remaining trees first, and writes results.sha256 when complete.
Use STOP to pause between roots. Before resuming, check the lock, inputs
and log, resolve any failure, then clear STOP and repeat the launch line.
For an early diagnostic use analyze.py --preview. After completion run

```sh
sha256sum --quiet -c results.sha256
OPENBLAS_NUM_THREADS=1 ../../.venv/bin/python analyze.py
```

Pass one constructs parent ordinals, verifies the baseline and checks
the number of visits and eligible raises by depth against the archived
observations. Within each root use the first 16 hex digits of its
observation SHA-256 XOR 20261220 as the NumPy seed. Pass two repeats the
checks, including exact equality of the parent arrays. Branch replay
uses an isolated TT generation, cleared heuristics and the original draw
history, NNUE weights, search ply and alpha window. The move under test
gets its nominal child depth plus normal safe check extension. Descendants
use the usual selective search with FP off. All eligible alternatives
share the original gap. Order within the retained and omitted groups
is unchanged. An observation can identify a retained cutoff without
searching the omitted group. No claim is made about its best move.

In records/*.json, warm is the original decision (0 no cutoff, 1
retained cutoff, 2 eligible cutoff). The three outcomes for h=0,1,2
encode 0 no cutoff, 1 retained cutoff exists, 2 only omitted moves cut.
Warm 2 does not by itself imply an irreplaceable cutoff. In summary.csv
the groups above and below use the diagnostic gap of that depth, original
selects warm 2 and loss means outcome 2 at h=0. The denominators of
persist, substitute and vanish include only h=0 losses. Emerge counts
new losses per sampled parent, not per initial non-loss. Both means
a loss persists at both extra depths. Gap bands start at their lower
endpoint, width 100, with gaps >=1000 pooled. Counts are raw; rates use
cell population divided by sampled count, with whole-root percentile
intervals. Empty intervals denote degenerate samples. A sparse cell
with no events provides no evidence of a zero population probability.

### Sensitivity of the two-ply comparison

Run parent-five/sensitivity.py in the completed replay directory for
influence.csv and paired.csv. This exploratory check uses 10,000 paired
root bootstrap draws, seed 20261221. Intervals are pointwise, conditional
on the sampled parents. They omit uncertainty from model choice and the
six excluded short roots. The denominator is sampled fresh h=0 cutoff
losses, weighted back to parent visits. Equal-root rates average each
contributing root's conditional percentage. They answer a different
question. No roots were excluded from the primary analysis.

| Depth | Persistent / substitute / vanished (%) | Equal root (%) | Original eligible cutoff subset (%) |
|---|---|---|---|
| 1 | 48.2 / 21.2 / 30.6 | 49.5 / 20.9 / 29.7 | 48.8 / 21.4 / 29.8 |
| 2 | 59.9 / 29.0 / 11.1 | 59.7 / 28.3 / 12.0 | 60.8 / 28.9 / 10.3 |
| 3 | 73.4 / 17.5 / 9.0 | 73.9 / 17.7 / 8.4 | 73.8 / 19.7 / 6.5 |
| 4 | 74.2 / 12.4 / 13.4 | 67.6 / 18.2 / 14.2 | 75.2 / 14.9 / 9.9 |
| 5 | 77.7 / 10.2 / 12.2 | 70.1 / 14.6 / 15.3 | 83.1 / 13.6 / 3.3 |

Deleting one root at a time changes any percentage by at most 1.88
points. D1 minus D2 disappearance is +19.5 points (95% +14.4 to +24.1).
D2 minus D3 substitution is +11.4 (+7.0 to +16.2). D3–5 persistence
differences all include zero. After removing the five largest contributors
per depth D1 disappearance remains 31.3% and D2 substitution 29.5%.

D5 has only 28 sampled disappearances from 20 roots. Endgames contribute
14 events and 65.3% of weighted disappearances. Of 76.5 weighted
disappearances, 63.5 had no original cutoff. Fresh replay changes search
state and the treatment of reductions. Do not equate replay-only losses
with opportunities to lose a real cutoff. The original eligible subset
still requires a fresh loss, so it is a sensitivity check only. Separate
the two populations and repeat with original search context before
attributing their difference to a particular heuristic.

Model persistence first and substitution conditional on resolution
second. The three outcomes sum to one. The second stage needs its own
support checks, especially at D4–5. Validate any phase effect on new roots.

### Matched warm-context replay — 2026-12-20

Purpose: separate the effect of replacing original search state from the
effect of deeper verification. The bridge cohort repeats exactly the 94
completed trees and the same sampled parent ordinals, move orders and gaps.
The expansion draws 100 additional completed roots per phase from the
previous 2,000-root development set with seed 2026122001. Reject overlapping
opening groups, games, start EPDs and root EPDs. Five sampled roots fell
short of depth 10 and were logged and replaced. These 300 are new to this
parent replay but have been used in earlier development experiments.

Fork just before the original ordered move loop, after the parent's TT,
draw and null-move handling. Run that loop twice for h=0,1,2, with no
mask and with a mask on this parent's later quiet nonchecking moves only.
Keep all descendant FP off. Each fork starts from the same warm TT,
killers, history, order, draw path, search ply, alpha window and NNUE state.
Use actual LMR and re-search logic at each nominal depth, including quiet
move indexing for skipped moves. Isolate score/PV buffers, roll back each
TT store in reverse order and restore histories and counters. Checks
require baseline root score, move and nodes, exact observation bytes across
passes, identical parent arrays, and the same h=0 unmasked cutoff class
as originally observed. For the bridge also require the original archive
digest and exact parent identity and sampling weights. Compare warm versus
cold as a combined intervention. It does not isolate a particular heuristic.

Let (F,R) denote unmasked and masked cutoff indicators. Because pruning
alters sibling search state, R can now be true even when F is false.
Use stored codes 0=(0,0), 1=(1,1), 2=(1,0), 3=(0,1). Condition on
code 2 at h=0. At h=2 interpret these respectively as vanished,
substitute, persistent and reversed. Report code 3 separately. Compare
the conditional proportions on all x≥0 and keep the high-gap subset
separate. These are parent decisions and do not measure root loss.

Frozen directory is build/futility-warm-20261220. For reproduction copy
the files in experiments/parent-warm/ to a new sibling of that directory.
Requires the original frozen D1 extension, local-risk, propagation and
five-depth runs. Use the same host's project Python environment.

```sh
export OPENBLAS_NUM_THREADS=1
python3 setup.py
../../.venv/bin/python select_roots.py
../../.venv/bin/python -u run.py --pilot
nohup setsid ./launch.sh </dev/null >>run.log 2>&1 &
```

Check run.log and results.sha256 before running analyze.py and influence.py.
The launcher uses six CPUs. To pause, create STOP and allow active jobs to
finish. Resume in place only after resolving errors and verifying hashes
and locks, then clear STOP and repeat the launch command. A new measurement
contract requires a new directory. Report pointwise 95% whole-root bootstrap
intervals (5,000 draws) with parent inclusion weights. Comparisons across
depths share roots. The two cohort estimates are separate. Influence checks
give every contributing root equal weight, drop individual roots and drop
the five largest weighted contributors per depth.

#### Warm-context results

Completed 08:42:09 CET. Verified all 394 roots, 69,079 sampled parents
and six paired search arms per parent. The bridge contains 16,567 parents.
The expansion contains 52,512. Percentages below are weighted among
h=0 losses at all nonnegative gaps, after two extra plies.

| d | Bridge persistent / substitute / vanished | Expansion persistent / substitute / vanished | Expansion reversed |
|---|---|---|---:|
| 1 | 43.35 / 22.47 / 34.18 | 44.22 / 22.91 / 32.86 | 0.02 |
| 2 | 56.70 / 28.33 / 14.97 | 56.01 / 30.50 / 13.47 | 0.02 |
| 3 | 66.60 / 21.24 / 12.16 | 68.46 / 20.10 / 11.33 | 0.11 |
| 4 | 68.08 / 19.22 / 12.70 | 65.77 / 20.33 / 13.91 | 0 |
| 5 | 67.83 / 20.71 / 11.46 | 64.84 / 21.38 / 13.78 | 0 |

On the bridge, D5 substitution rises from 10.18% cold to 20.71% warm,
a paired difference of 10.53 percentage points (95% 5.72–15.20).
The h=0 conditioning set itself can change. D5 persistence falls from
77.65% to 67.83%. There is no evidence here for extrapolating a strictly
increasing persistence curve through D5.

In the expansion D1 minus D2 disappearance is +19.39 points (16.42–22.22).
D2 minus D3 substitution is +10.41 points (7.91–12.83). Removing any
one root changes these reported component rates by less than one point.
Removing the five largest contributors at each depth gives 31.85% D1
disappearance and 30.43% D2 substitution. The earlier D5 endgame spike
does not replicate. D5 disappearance is 15.14% opening, 13.09% middlegame,
12.73% endgame. This does not justify a separate endgame correction.

Gap conditioning matters. At x >= 250 only 0.00893% of eligible D1 parent
visits lose the original cutoff (95% 0.00661–0.01179%). Of those losses
62.57% persist, 25.14% have a substitute and 12.29% vanish (7.14–18.01%).
There were 174 sampled losses in 86 roots. At D5 x >= 752 there are only
10 sampled losses on seven roots. Do not assign the pooled 32.86% D1
disappearance rate to margin 250 or infer a precise D5 tail correction.
Model dependence on x before choosing a separate depth family. The
expansion shares the development corpus with previous work and the
measurements do not establish game strength.

### Ordering diagnostic, 2026-12-20

In the frozen version the FP gate requires a non-PV node. The first
ordered move is always exempt. We test two distinct predictions on the
FP-off final iteration at search depth 10.

1. For finite non-PV parent invocations with x ≥ 0 that reached the move
   loop after TT and null-move handling, count first-move cutoffs divided
   by all move-loop cutoffs. Include parents that never got to a prunable
   move. Separately count how often a cutoff by an eligible move came
   from the first eligible quiet move. Record whether the first move was
   the valid TT preference. Comparisons across d describe different node
   populations and do not establish the causal effect of depth.
2. On the exact warm sample, repeat the unmasked and masked h=0 and h=2
   searches, checking cutoff classes, work, LMR counts and baseline bytes.
   From the same initial state protect one extra move, either the first
   eligible quiet move or one uniformly random eligible move. Use one
   draw per parent, shared across horizons, including the possibility of
   picking the first. Keep order, quiet indices and other rules unchanged.
   Rescue is the fraction of unmasked-only cutoffs recovered by each arm.
   Also count broken cutoffs among masked successes. Node savings compare
   aggregate child search work at sampled parents with the unmasked arm.
   These are local savings and cannot be summed as whole-search savings.

On initial losses predict persistence at +2 with weighted logistic
regression. Fit on 94 roots, check on the later 300. Compare a constant,
inverse remaining depth, D1/D2/D3–5 groups, individual depths, log gap
log(1+x/100), interactions, actual ply, and ordering features (TT move
first, log one-based first eligible index and log eligible move count).
Report weighted Brier score and paired root bootstrap differences on the
second sample with fits held fixed. This is exploratory since the grouping
was suggested by those samples. It is not a strength estimate.

The frozen run is build/futility-order-20261220. For a new run, copy the
parent-order scripts and the exact roots.json from futility-warm-20261220
to a sibling of that directory. Run setup.py, run.py --pilot, launch.sh
and analyze.py in order, using the project Python environment with
OPENBLAS_NUM_THREADS=1. Verify results.sha256 before analysis. The
ordering.csv first_move and first_quiet rates use complete counts.
Other arm comparisons use the existing stratified sample and inverse
inclusion weights. Retain the bridge and expansion rows separately.

### Seventeen D2 margins, D1 fixed at 250

Use fit_d2_sweep.py with build/futility-d2-17-20261219 as argument.
All 2,000 development and 1,200 validation records completed. The
development-fitted 1M-judge hyperbolic depth gain is 0.471/(1+m/246).
Subtracting the fitted signed-cost curve 0.2114 exp(−m/125.5) from
0.2319 times this gain suggests 416 (400 on the measured grid). The
exponential depth alternative gives 353. These are poorly identified.
The primary fit disables D2 in 10.9% of bootstrap draws and the central
95% of enabled optima spans 0–1000. At 200k the corresponding point
optima are 644 and 507. Ignoring incidental gains by fitting positive
downside alone suggests disabling D2.

On the reused second sample, net expected-score prediction RMSE with the
hyperbolic depth model was 0.110 for signed cost, 0.355 for downside
and 0.057 when ignoring cost altogether (1M judge, percentage points).
This weak transfer is evidence against relying on those cost estimates
for selection. It does not show zero true pruning cost. At margin 300
direct net gain was +0.110 on development and +0.180 on validation.
The latter exceeds margin 250 by 0.041 points (paired 95% −0.035 to
+0.122). Treat the best validation point as exploratory among 17 margins.
No timed acceptance or profile change follows.

### Ordering results

All 69,079 sampled parents across 394 roots passed replay checks.
See build/futility-order-20261220/{ordering.csv,models.log} in the main
workspace. On the 300 expansion roots, percentages across all gaps
x ≥ 0 at the original horizon were as follows.

| d | First move among cutoffs | Rescue first eligible | Rescue random | Paired advantage, pp (95%) | Local savings masked → protect first |
|---|---:|---:|---:|---:|---:|
|1|87.4|39.9|11.0|28.8 (25.5–32.4)|57.5 → 52.4|
|2|87.0|35.5|8.5|26.9 (24.8–29.0)|76.7 → 71.2|
|3|90.6|47.5|9.9|37.6 (34.7–40.5)|41.0 → 33.9|
|4|91.8|49.9|8.2|41.7 (38.3–45.0)|34.2 → 24.3|
|5|92.8|48.5|9.3|39.2 (35.6–42.8)|38.1 → 27.9|

The TT preference was present at 21.9%, 60.7%, 74.1%, 80.8% and
86.2% of these census nodes respectively. Without it, first-move shares
were 85.8%, 82.0%, 82.6%, 81.8% and 80.5%. Thus the aggregate trend
alone is weak evidence of a depth effect. Among losses at both horizons,
protecting the first eligible move rescued both in 33.5%, 33.2%, 44.9%,
45.8% and 46.8%. This suggests weaker discrimination among later quiet
moves at D1–2. Order was held fixed, so the intervention measures the
value of an exemption under current ordering. It cannot isolate PVS.

Persistence fits used 5,071 initial losses and evaluated 16,169 more.
Brier scores were 0.24998 constant, 0.24306 grouped, 0.24316 shared gap
slope, 0.24195 group-specific slopes, 0.24133 adding ply and 0.24044
adding ordering features. The last change was −0.00089 (paired 95%
−0.00155 to −0.00017). The ply change alone included zero. In the full
model log-gap slopes were −0.331, +0.673 and +0.289 for D1, D2 and D3–5.
Keep the interactions for further checks. Ordering provides modest extra
information and leaves the D1 slope reversal intact. Before testing games,
compare the extra exemption against a margin-only change at matched
whole-root work, using actual candidate thresholds and independent roots.

### Whole-root extra quiet test, 2026-12-20

Run directory build/futility-extra-quiet-20261220 in the primary checkout.
Use extra-quiet scripts there with engine.py, probe.cpp, weights.bin,
stockfish-16 and the original probe (named original) from
futility-d2-17-20261219. The frozen g4-1450-900-12 search gets one
exemption per node at the target depth on the first otherwise pruned
move. Retain normal ordering, LMR and checks. The unmodified mode
matched the original in both smoke comparisons on one root.

Using seed 2026122021, draw 600 distinct openings from the D1 vs off
match after exclusions, one full history per opening. Within each phase
use 50 roots for cost calibration and 150 for confirmation. Test D1
250 alone and D2 300 with ordinary D1 250. Deeper FP remains off.
For each target compare with ordinary margins increased by 0, 25, 50,
75, 100, 150, 225, 350 or 550. Select closest aggregate depth-10
node count, preferring the smaller margin for exact ties. Keep the
unchanged margin too. Report actual cost mismatch on confirmation.

Primary comparison is paired move quality at 500k Chilo nodes using
Stockfish 16 at 1M nodes per distinct move. Use 200k judge as sensitivity,
depth 10 as a fixed-depth check, and paired whole-root bootstrap intervals
including ties. Inspect completed depth, signed expected score and
downside separately. Cost matching refers to nodes, not elapsed time.
A proxy improvement would require further match evidence.

#### Recovery after the depth cap

The original runner exhausted its three attempts on validation-endgame-186
(a development root despite the source ID). D1+ returned d1h1 mate in
one at every completed iteration. The last completed depth at 100M nodes
was 8 (44,134,537 nodes). The runner tried to read iteration 10 and
raised KeyError. No validation rows had been measured.

Use resume.sh in the run directory with output appended to run.log.
The original SHA256SUMS remains unchanged. recovery.sha256 pins the
recovery code and retained.sha256 covers the 149 completed development
rows. Each new lane is checkpointed. On an exact 100M cap before depth
10 keep the final completed result under capped and depth10 null.
Other unexpected early stops fail. Use complete paired roots across the
grid for calibration. Report cap counts by lane and use paired complete
cases for depth-10 diagnostics. Always retain all fixed-budget decisions
including capped cases for the primary comparison. The depth analysis
therefore conditions on completion and may underrepresent expensive
positions. The node caps and engines are unchanged. The subprocess
timeout was increased to 900 seconds.

#### Extra quiet results, 2026-12-20

Verified all input, recovery, retained and final checksums. Run
extra-quiet/analyze.py from build/futility-extra-quiet-20261220 using
the project Python. Calibration on 149 complete roots selected ordinary
250 at D1 and 450 at D2. Endgame 186 capped in every calibration lane.
Validation includes 450 fixed-budget roots and 448 complete depth-10
roots (154 and 192 capped in every lane).

Results below subtract the ordinary control from the exemption. Score
is Stockfish 16 expected score in percentage points at 1M nodes per
move, with identical moves contributing zero. Intervals use 10,000
paired bootstrap draws within phase, conditional on selected controls.

| Exemption vs ordinary | Moves changed at 500k | Mean depth change | Score at 500k (95%) | Depth-10 aggregate node change | Depth-10 score (95%) |
|---|---:|---:|---:|---:|---:|
| D1 250 vs 250 | 2 | +0.002 | −0.040 (−0.119, 0) | +0.99% | +0.0008 (0, +0.0021) |
| D2 300 vs 450 | 33 | +0.007 | −0.186 (−0.550, +0.104) | +0.43% | +0.110 (−0.012, +0.274) |
| D2 300 vs 300 | 20 | −0.004 | −0.163 (−0.513, +0.086) | +1.51% | −0.108 (−0.425, +0.153) |

At 200k judge nodes the three fixed-budget differences were −0.050,
−0.144 and −0.187. D1 changed moves only when finishing shallower.
Opening 083 accounts for its entire 1M deficit. For D2 versus 450 the
nine gains averaged over all roots contributed +0.093 and nine losses
−0.279. Three losses (opening 071, middlegame 197, opening 169) made
up 121.35 of 125.60 gross lost points. No single removal reverses the
sign. In an exploratory split, 381 equal-depth roots contributed
−73.75/450 of the overall −83.80/450. Conditioning on achieved depth
cannot identify causality. No consistent gain supporting a match here.
Keep the three persistence groups separate from this policy decision.

### Severity follow-up, 2026-12-20

In build/futility-extra-quiet-20261220 use extra-quiet/deep.py locally
to rejudge both moves on all 33 D2 protected versus ordinary 450
disagreements at 500k nodes. Stockfish 16 gets 4M nodes per restricted
move with a clean game state, one thread and 64 MiB. Run trace.py for
the three large original losses and severity.py for the summary.
All scores below use the same sf16 expected-score transformation.

Replay identified two mechanisms. On opening 071 all three policies
preferred a2a4 at depth 8, then d4c6 at depth 9. D2 300, 450 and
protected 300 completed depth 9 at 473,467, 480,610 and 579,464 nodes.
Thus a 500k cap separated them. On middlegame 197 and opening 169
ordinary 300 already chose the same moves as protected 300 at the same
depths (8 and 6). At depth 10 all three agreed in both positions.
Those two losses against 450 cannot be assigned to the exemption alone.

Separately, on the older ordinary D2 sweep, compare each of 17 margins
against D1 250 alone at 500k. A large swing is at least 10 percentage
points in Stockfish 1M expected score. This exploratory threshold is
different from a 25 cp cutoff. Count each root once per sign across
all margins. It measures sensitivity to the grid, not the probability
for any one setting. Column groups 0, 1, 2 and 13 in severity.py mark
a D1 move change between iterations h−2 and h−1, h ≤ 8, absolute D1
score ≤ 150, and any change over the final three iterations. Here h
is the last completed D1 depth. Intervals use 3,000 whole-root draws
within each group. Both samples have been inspected before.

| Sample | Final three D1 moves | Roots | Any changed move | Large loss | Large gain |
|---|---|---:|---:|---:|---:|
| Development | Stable | 1,425 | 406 | 27 | 22 |
| Development | Changed | 575 | 395 | 41 | 31 |
| Validation | Stable | 927 | 195 | 16 | 10 |
| Validation | Changed | 273 | 180 | 12 | 22 |

Among changed margin/root pairs, the large-loss rate was 5.2% stable
versus 7.7% unstable in development and 6.2% versus 5.3% in validation.
Both paired-lane cluster intervals for the difference span zero.
Using only the earlier two iterations weakened the validation loss
contrast to 23/1,014 versus 5/186. Instability is useful for sampling
disagreements. It has not established a reason to raise a margin.

#### Proposed single-core cloud work

To separate iteration boundaries from same-depth effects, use the
3,200 older full histories and frozen g4-1450-900-12 probe. First
verify build parity on a small local subset. On one cloud worker
search only ordinary D2 300 and 450 with D1 250 to depth 10, saving
all iterations, best moves, scores and cumulative nodes. Reuse verified
D1-only traces locally (3,173 depth 9 and 3,138 depth 10), filling
missing D1 depths with the same probe if needed. Keep the 100M cap,
report incomplete lanes explicitly, and checkpoint per root and
setting. Start with a balanced 60-root throughput pilot before
estimating time. At the observed mean completed D1 cost, two passes
would be roughly 7.7 billion nodes before expensive capped cases.
Measure actual cloud throughput and the slow tail separately.

Return compact traces with hashes. Locally judge only missing distinct
moves with the matching Stockfish contract. Compare 9 and 10 separately,
using D1 moves at 7 and 8 as an earlier signal fixed for both depths.
Estimate probability of disagreement and signed severity conditional
on disagreement separately. Keep the original root frequencies and
bootstrap by root across all settings and depths. This plan has no
remote launch or transfer attached.

#### Deeper judge results

All 66 restricted searches completed and deep.sha256 verified. As for
the previous budgets, use the last exact PV score. The budget is 4M,
and 15 of 66 last exact reports were below 3.9M (minimum 2,220,568).
Across all 450 roots including ties, protected 300 minus ordinary 450
was −0.162 percentage points (5,000 phase-stratified root draws, 95%
−0.495 to +0.093). The three original losses remained the three largest
at −30.50 (071), −46.45 (197), and −31.70 (169), or 108.65 of 115.40
gross lost points. No evidence of playing strength is inferred.

### Factoring same-depth damage while cloud traces run

Run experiments/factor_damage.py with the primary build directory
as its argument (project Python, OPENBLAS_NUM_THREADS=1). Output is
in build/futility-factor-20261220/results.log. Verified the D1 and D2
result checksums. Compare each candidate at its completed depth under
200k, 500k and 1M Chilo nodes with the control at that same depth.
D1 uses FP off, D2 uses ordinary D1 250. These depths vary with the
candidate. This differs from the cloud's common depths 9 and 10.
Retain roots with all references across all margins and budgets,
1,995/1,199 for D1 and 1,991/1,197 for D2 (development/validation).
The samples were previously inspected. Bootstrap 4,000 times by whole
root independently within each sample, refitting development each time.

Let X be Stockfish 16 expected score of the control move minus that
of the candidate, in percentage points. For a changed move define
A = mean absolute X, C = mean X, and B = C/A. Pool by changed
observations, retaining tied values. Signed cost is P(change) A B.
B is the imbalance in magnitudes, not a frequency. Zero imbalance
does not establish zero individual risk.

| Study, 1M judge | A | C (95% interval) | Loss contribution | Gain contribution |
|---|---:|---:|---:|---:|
| D1 development | 4.59 | 0.63 (−0.27, 1.59) | 2.61 | 1.98 |
| D1 validation | 4.41 | −0.15 (−1.70, 1.27) | 2.13 | 2.28 |
| D2 development | 4.37 | 0.56 (−0.13, 1.24) | 2.47 | 1.90 |
| D2 validation | 4.36 | −0.16 (−1.19, 0.77) | 2.10 | 2.26 |

Both absolute and signed slopes against log(1+m/100) include zero
in both samples. D1 has only 13 validation changes at 250 and none
at 500 across three budgets. Its pooled estimate mostly reflects
aggressive margins. Absolute D2 changes ≥10 pp account for about
79.5% of absolute movement and 96.5% of squared movement in each
sample. Clipping symmetrically at 10 gives D2 signed means +0.078
and −0.206. Clipping changes the estimand and is exploratory.

Fit P(m) = p0 exp(−(m/s)^k) by least squares over margins. Development
(p0,s,k) is (0.1828,66.94,0.95) at D1 and (0.2111,677.51,0.55) at D2.
An ordinary exponential suffices at D1. Replacing only p0 by the
observed zero-margin rate on the other sample reduces prediction RMSE
across positive margins from 0.415 to 0.154 pp and 3.468 to 0.709 pp
respectively. This uses target-sample calibration. The shape was
explored on these data and needs independent checks.

Given measured validation P, pooled development A predicts D2 mean
absolute movement with 0.039 pp RMSE. Pooled C predicts signed cost
with 0.082 pp RMSE, versus 0.056 for predicting zero. No reliable
signed optimum follows. For the cloud data estimate P without Stockfish
at both depths, then judge missing changed moves locally and check
A and B separately. Keep the primary analysis unclipped and report
large swings by sign, retaining paired root uncertainty.

### Symmetry by severity

Run experiments/symmetry.py with the primary build path and output CSV
as arguments. See build/futility-symmetry-20261220/{bands.csv,run.log}.
Use the same complete roots and 4,000 root bootstrap draws as the
factorization. Each observation is a margin and Chilo budget at one
root. Ties count toward mean signed cost per changed move but have
no sign. Round to eight decimals before assigning sf16 expected-score
percentage points to lower-inclusive bands. Loss means the control
scored better. The CSV also gives the mean loss fraction weighting each
contributing root equally. Here are observation-weighted losses among
non-ties with the 1M judge.

| Absolute swing | D1 dev | D1 val | D2 dev | D2 val |
|---|---:|---:|---:|---:|
| (0,1) | 48.2% | 50.0% | 44.5% | 52.0% |
| [1,5) | 51.9% | 48.0% | 51.4% | 51.2% |
| [5,10) | 38.9% | 76.2% | 47.9% | 51.5% |
| [10,25) | 40.4% | 29.2% | 44.1% | 33.6% |
| ≥25 | 64.3% | 55.8% | 65.1% | 55.0% |
| All | 49.4% | 50.3% | 48.8% | 49.7% |

The D2 ≥25 band came from 103 and 43 distinct roots. Pointwise
95% intervals were 52.8–75.9% and 38.0–75.4%. This band contributed
+0.715 and +0.212 pp per changed move. The 10–25 band contributed
−0.128 and −0.372 pp. The 200k judge put only 345/870 and 281/444
of those midrange observations in the same band. For ≥25 the counts
were 619/767 and 276/333. Of the latter shared extremes, none changed
sign, yet their development loss/gain count was 428/191 and validation
137/139. Repeated observations from a root can dominate these counts.

Exploratory joint check: randomly reverse all signs together at each
root 20,000 times. Compare the maximum across five bands of absolute
summed root count differences divided by the square root of the sum
of squared root differences. This assumes independent roots and joint
sign symmetry within each root under the null. At 1M, p values were
0.399 and 0.115 for D1, 0.096 and 0.269 for D2. At 200k only D2
development was below .05 (0.019 versus 0.923 on validation). This
adjusts for bands within one comparison only. The samples were reused.
No replicated directional bias or evidence establishing exact symmetry.
Keep both signs in cost estimates and report absolute risk separately.

### Local move-order noise baseline, 2026-12-20

Run under build/futility-noise-20261220 on the main checkout. Frozen
g4-1450-900-12, D1 250 only, 24 MiB. Same root order as the D2 cloud
package (2,000 development and 1,200 validation). Take engine.py,
probe.cpp, probe (as original), weights.bin, stockfish-16 and
results.sha256 (as prior.sha256) from futility-d2-17-20261219. Copy
roots.json from the cloud payload. Use order-noise/compile.sh and
verify SHA256SUMS. Six phase/split smoke checks at depth 8 reproduced
the original output fields and stored iterations, activated tie swaps
and reproduced the first seed. Use bash launch.sh with output appended
to run.log. STOP pauses after active roots. Resume with the same launcher
after clearing STOP. Cache entries are per search and records per root.

Only at non-PV nodes with two plies left, shuffle contiguous groups of
equally ranked quiet moves after index zero, using position-keyed
Fisher-Yates with seeds 2026122001 and 2026122002. The root, PV,
QS, first move and all futility parameters retain their ordering rules.
History, LMR and transposition effects can propagate. This measures
sensitivity to this specific tie breaker. It does not isolate a universal
noise distribution. Reuse verified normal-order iterations, rerunning
missing depth-10 controls with prefix parity. Record capped iterations
at 100M. For distinct moves reuse the matching local Stockfish 16
labels or fill missing ones at 200k and 1M nodes per restricted move.

Run report_noise.py from the measurement directory. Separate samples,
depths 9 and 10 and judges. Primary contrast is normal expected score
minus the average across the two random searches, 1M judge. Compare
the two seeds as a symmetry check. Retain all three searches together
in 4,000 whole-root bootstrap draws. Report incomplete counts and
absolute swings including ties. Seed symmetry alone cannot establish
that randomization is neutral relative to normal ordering. Do not
subtract the estimated noise from FP costs without a transfer check.

#### Noise baseline results

Verified SHA256SUMS and results.sha256 after 3,200 roots, 57m55s.
Run report_noise.py and pooled.py from build/futility-noise-20261220
with the project Python. Complete three-way comparisons cover 3,198
roots at depth 9 and 3,187 at depth 10. Normal minus randomized
expected score is positive for damage. At 1M judge nodes, pooling
available depth and seed comparisons with whole-root resampling gave

| Sample | Changed at 9 / 10 | Signed pp per comparison (95%) | Absolute pp per changed move (95%) | Loss / gain ≥25 pp |
|---|---:|---:|---:|---:|
| Development | 13.00% / 14.19% | −0.042 (−0.154, +0.076) | 3.80 (3.03, 4.65) | 24 / 28 |
| Validation | 9.97% / 12.11% | −0.043 (−0.180, +0.083) | 3.37 (2.29, 4.62) | 15 / 12 |

All separate depth and judge signed intervals include zero for both
normal versus random and seed A versus B. Swings ≥10 pp account for
76.8% and 73.4% of absolute movement. Thus large swings can arise with
unchanged FP settings. This does not prove equivalence or justify
subtracting a universal noise constant. Compare cloud D2 policies
against the same D1 control at matching root and depth, clustering
both seeds, depths and margins by root. The prior 4.4 pp estimate used
different budgets and depths.

### Five-hour local D3 sweep, 2026-12-20

While awaiting the cloud control, measure the third depth group on
the identical 3,200 roots. Hold D1 250 and D2 300 fixed, with ordinary
ordering and D4+ off. This is a conditional calibration choice. The
first D3 margin is the net-specific 174. Cover the range first, then
fill intermediate values in the order frozen in d3-local/run.py.
Each margin covers both samples before the next starts. Reserve
incomplete margins for exploratory work or exact continuation. Keep
the original development and validation split.

The main checkout's build/futility-d3-20261220 contains the run.
Use the d3-local files, plus engine.py, weights.bin, stockfish-16,
original (probe) and prior.sha256 (results.sha256) from
futility-d2-17-20261219. From futility-noise-20261220 take roots.json
and noise.sha256 (results.sha256). Both source directories remain
required for hash-checked score reuse. The only probe source change
admits max FP depth 3 instead of 1 alongside 2. Link the same frozen
objects. On six phase/split smoke roots the D2 control matched the
original and D3 174 pruned and repeated exactly at search depth 8.

Run bash launch.sh with output appended to run.log for a five-hour
window, six workers, no automatic second window. STOP drains active
roots. Records are saved per margin/root and labels per root. Each
launch verifies any preceding checkpoint. Record completed depths
9 and 10 only where reached (100M cap). Stockfish 16 locally labels
missing distinct moves at 200k and 1M nodes. A completed record has
both labels for every available target depth. SHA256SUMS freezes
inputs and checkpoint.sha256 covers saved results after a clean stop.

When available, match cloud lane 300 by root and depth as the D3-off
control. Verify identity and fill missing control labels locally.
Report completion, excess node cost, disagreement, signed and absolute
expected-score differences, conditional severity and tail counts
with paired whole-root uncertainty. Compare D3 to the earlier groups
at common depths, keeping rare incomplete searches visible. No game
or profile change is implied.

### Cloud D2 and local D3 comparison

The 2026-12-20 return chilo-d2-depth-20261220-results.tgz matched
19efe346fd175b506099ddcd0b0e26a91d926b77b03c654c2ac5aa8f7b3a99fd.
All 6,462 records matched their manifest, checksums and roots. All
62 extra D1 control traces agreed exactly with the local reruns.
Local D3 stopped at the five-hour checkpoint with 17 complete margins.
Exclude 250 (1,074 roots). D3 and noise checksums verified.

Run cloud-d2/joint/{merge,judge,analyze,sensitivity}.py in that order
in build/futility-joint-20261220 with project Python and single-thread
BLAS. Use roots.json, engine.py and stockfish-16 from the local D3 run.
Only seven additional moves needed judging. summary.csv includes
per-depth and pooled results. Positive cost is deterioration in sf16
expected-score percentage points. Pool 9/10 equally on roots with all
traces, 1,998 development and 1,189 validation. Intervals use 4,000
whole-root draws, pointwise across the reused grid. At depth 9 alone,
2,000 and 1,198 roots qualify. All results below use the 1M judge.

| Addition | Dev / validation saved nodes (%) | Dev / validation cost (pp) |
|---|---:|---:|
| D2 300 over D1 250 | 20.40 / 27.42 | −0.019 / −0.157 |
| D2 450 over D1 250 | 18.50 / 26.16 | +0.016 / −0.047 |
| D3 174 over D2 300 | 12.40 / 15.18 | +0.139 / +0.215 |
| D3 500 over D2 300 | 9.49 / 12.27 | +0.149 / +0.050 |
| D3 750 over D2 300 | 6.89 / 11.60 | +0.019 / +0.040 |

At D3 174 the incremental intervals were [0.005,0.280] and
[0.045,0.402]. 200k judge means were +0.132 and +0.186. Against D1
alone the full tuple costs +0.120 and +0.058, both intervals span
zero. Across 17 equally weighted D3 settings mean costs were +0.083
[0.012,0.160] and +0.081 [−0.004,0.169]. The D2-only validation gain
was weak on development. Treat this as exploratory. The tie baseline
uses D1 alone so cannot isolate D3 noise. Aggregate work is sensitive
to expensive roots. D3 2000 saved 8.72% in validation with zero median
savings. Test realized depth and quality at equal budgets before
selecting any margin. No change to playing defaults.

### D3 utility fit from completed iterations

From build/futility-joint-20261220 run utility_data.py (82 missing
moves on 82 roots, Stockfish 16 locally at both budgets), parity.py
and utility.py from experiments/cloud-d2/joint with project Python
and OPENBLAS_NUM_THREADS=1. See utility.csv (judge 1 = 1M, 0 = 200k)
and utility.log. Keep the 1,998/1,189 complete roots and 17 margins.
Resample roots 3,000 times keeping budgets, moves and margins paired.
Pointwise intervals refer to these previously examined populations.

For each of 200k, 500k and 1M Chilo nodes take the deepest iteration
completed within budget, capped at 10. Let h be D2 300's depth and d
the D3 candidate's. For Stockfish expected score q in percentage points
and control move R, candidate move C, split observed utility exactly:

    H = d − h
    G = q(R_d) − q(R_h)
    D = q(R_d) − q(C_d)
    U = G − D = q(C_d) − q(R_h)

This is an accounting identity. The value of an extra ply depends on
which roots reach it. Equal weight per budget. At equal d, P is the
probability of different moves, A is mean absolute D per change, and
B is total D divided by total absolute D. Thus D averaged across roots
is P A B. This sample differs from averaging depths 9 and 10 directly.
The D2 control matched all 7,617 saved searches completed at depth ≤10.
Another 1,944 previously reached greater depth. The control reached
the ceiling or higher in 14%, 36%, 65% on development and 15%, 37%,
66% on validation. The ceiling masks additional depth gains.

Unweighted least squares across margins on development yielded
H(m) = 0.12781 exp(−m/691.32) and P(m) = 0.13970 exp(−m/654.08).
Validation RMSE was 0.0069 ply and 2.08 percentage points respectively.
Estimate k = sum G / sum H and pool A and B across the whole grid.
With the 1M judge, development k = 0.613 [−0.099,1.425], A = 4.82
[3.98,5.76], B = 0.173 [−0.015,0.350]. Validation k = 0.985
[0.452,1.598], A = 4.17 [3.00,5.43], B = 0.381 [0.139,0.582].
The development slope of B on log(1+m/100), weighted by absolute
movement, was 0.027 [−0.104,0.160]. This leaves a constant plausible.

Maximize k H − A B P over 0–2000 by 5 plus off. With 1M judge the
exponential and inverse fits choose off (60% and 64% of bootstrap
draws). The exponential validation RMSE was 0.041 pp versus 0.048
predicting zero, 0.085 assuming zero damage. With the 200k judge
the exponential optimum is 775 with predicted +0.002 pp and nearest
tested 750 observed −0.007 [−0.092,0.075] on validation. The sweep
does not identify a trustworthy interior optimum.

At 174 validation G = +0.086 and D = +0.214, net −0.127 pp. At 0
the 200k Chilo budget alone gave +0.147 [−0.078,0.386] development
and +0.152 [−0.055,0.379] validation, but the gains came from different
terms and faded at larger capped budgets. A useful next test is
direct uncapped fixed-node runs of off, 0, 174 and 750 with identical
histories. No playing-strength or adoption conclusion.

### Overnight D3 fixed-node work and D2 timed test

On 2026-12-20 started the separate timed D2 test in
~/fastchess/sprt-runs/g4-d2-300-vs-d1-250-20261220. Frozen source
538d147913cd2ff41d42fb630dfbdec3278a6b99, g4-1450-900-12, D1 250
on both sides, D2 300 only on the candidate. Both builds passed
clock smoke and three completed-search parity checks. Seed 285600007,
2,880 unique paired openings, 10+0.1, four games concurrently, 24 MiB,
one thread, TB off, partial root enabled. Normalized SPRT [0,2] at
.05/.05 or 5,760 games. First pair and autosave verified.

The cloud-d3 package uses the same engine objects and static linkage
as cloud-d2 with the local D3 probe. Run all four D3 settings off, 0,
174 and 750 independently at 200k, 500k and 1M Chilo nodes on 3,200
histories. D1 250 and D2 300 fixed in all lanes. Recheck the off lane
against archived fixed-node decisions before merging. Record full
iterations for same-depth attribution where available, including depths
above 10. For d beyond the control's 1M trace, extend that reference
locally if needed. Judge missing moves locally with Stockfish. Retain
development/validation splits and paired roots. The cloud package
is independent of the timed match and requires operator deployment.

#### D3 cloud depth-64 recovery

The original validator assumed exact budget exhaustion below 64.
After progress line 2037, local replay failed on zero-based root 171
(endgame-0120), margin 0 and 1M nodes. The frozen engine completed
its maximum depth 64 at 749,418 nodes with h2g1, score 0. Use
cloud-d3/recover64.sh to verify the original package and generate
resume64.py beside run.py. Accept a depth-64 result only when the
last completed count equals total and total is within budget. Mark
depth_limit on those records. All other checks and the original
contract are retained. The original collector can read both formats.
Report depth-limit events separately and check paired estimates
excluding affected root/budgets. Tested the offending search,
ordinary output parity, invalid stops and resume with an existing
record locally. Remote completion pending.

### D2 timed result and D3 uncapped return, 2026-12-21

Both match directories under ~/fastchess/sprt-runs verified against
their input checksums. PGN counts and outcomes, logs and final state
agree. All rounds paired the same opening with swapped colors. All
terminations normal. No engine defaults changed.

| Comparison at 10+0.1 | Games | W / L / D | Elo | Outcome |
|---|---:|---|---:|---|
| D1 250 vs FP off | 1,680 | 556 / 455 / 669 | +20.91 ± 12.24 | capped, LLR 0.76 |
| Add D2 300 vs D1 250 | 4,488 | 1,548 / 1,164 / 1,776 | +29.80 ± 7.40 | H1, LLR 2.95 |

D2 finished in 09:23:03 with 54.28%, pentanomial [117,429,885,579,234],
normalized Elo +41.11 ± 10.16 at normalized [0,2]. The timed result
supports enabling D2 300 under the tested conditions. It does not
establish an optimum or justify adding the two Elo figures.

PGN move annotations with positive depth, weighted per move. Intervals
resample opening pairs 3,000 times. Piece counts approximate phase.
The time-control engines used partial root results, so reported depth
differs in meaning from the completed-only fixed-node measurements.

| Quantity | D1 match control → trial | D2 match control → trial |
|---|---:|---:|
| Mean depth | 8.694 → 8.759 | 8.750 → 8.937 |
| Difference (95%) | +0.065 (0.050,0.079) | +0.187 (0.177,0.197) |
| Mean nodes | 132,329 → 127,756 | 123,327 → 125,430 |
| Mean seconds | 0.2118 → 0.2117 | 0.2116 → 0.2116 |
| Depth ≥10 | 25.02% → 25.73% | 24.92% → 27.61% |
| Depth ≥12 | 8.67% → 8.71% | 8.78% → 9.30% |
| Delta, ≥26 pieces | +0.139 | +0.296 |
| Delta, 13–25 pieces | +0.098 | +0.263 |
| Delta, ≤12 pieces | +0.018 | +0.097 |
| Delta, first ply only | +0.100 | +0.229 |
| Delta, first 20 plies | +0.130 | +0.291 |

Dividing timed Elo by all-move depth gain gives about 322 and 159
Elo/ply, or 161 and 102 using only the first 20 plies. These ratios
depend on the denominator, game trajectories, concurrency and other
search effects. They are descriptive and unsuitable as universal
coefficients.

#### Cloud evidence and analysis

Archive chilo-d3-nodes-20261220-results.tgz matched the user digest
48788a2ddc12a6e19fdc4fc565de3fbff67d55b20c6d2192cdd0865c5b94c870.
In the primary build/futility-results-20261221 directory use the
cloud-d3/analysis scripts with project Python and single-thread BLAS.
Inputs include engine.py and stockfish-16 from futility-joint-20261220,
probe, roots.json and weights.bin from the local cloud-d3 package.
Run import_nodes.py, freeze inputs.sha256 over rows/*.json, probe,
roots.json, stockfish-16, score.py and engine.py, then bash launch.sh.
Run model.py (includes measured.py), controls.py, robustness.py and
timed.py. The original measurements and PGNs stay in their directories.

All 38,400 record hashes, IDs, budgets and lane assignments verified.
The 9,600 off records matched archived D2 300 exactly and the shorter
iterations matched longer trace prefixes. Eight depth-64 hits across
four development roots (endgames 0120, 0478, 0093 and 0222), all at
1M. Keep them in direct comparisons and assess sensitivity separately.
Stockfish 16 judged 18 missing direct moves at 200k and 1M nodes.
1,150 D2 controls needed extension for same-depth attribution. Reuse
the frozen probe and match every saved iteration before using new
depths, flagging incomplete searches at the 100M safeguard.

#### Results without the depth-10 ceiling

Local label and extension verification completed. Two control extensions
reached the 100M safeguard (endgame-0120 25/64 and validation-endgame-187
17/19). Direct comparisons retain all roots. The pooled fit excludes
four depth-limit roots and the additional incomplete validation root.
Stockfish 16 1M expected-score gain in percentage points, equal weight
per budget, positive favors D3. Use measured.csv, model.log, timed.log,
controls.log and robustness.log in the results directory. Intervals are
pointwise whole-root bootstrap estimates on previously used samples.

| D3 | Avg depth gain dev / val | Net dev (95%) | Net val (95%) |
|---|---:|---:|---:|
| 0 | 0.228 / 0.226 | +0.050 [−0.104,+0.213] | −0.025 [−0.165,+0.107] |
| 174 | 0.140 / 0.135 | −0.027 [−0.161,+0.098] | −0.151 [−0.281,−0.039] |
| 750 | 0.055 / 0.062 | −0.061 [−0.148,+0.027] | −0.004 [−0.111,+0.097] |

Without the ceiling the D3 174 validation gain in depth grows from
0.091 to 0.135. Its +0.086 depth benefit is outweighed by +0.237 cost.
Across the three margins, the development exponential fits for H and P
are 0.2082 exp(−m/516.9) and 0.1650 exp(−m/554.0). The pooled
development / validation estimates for k are 0.598 / 0.662, A is
4.83 / 4.12, B is 0.176 [0.014,0.323] / 0.406 [0.209,0.579].
Both inverse and exponential models prefer off over the three settings,
but only about 56% of development bootstrap refits choose off.
The shapes have only three non-off observations and the imbalance
estimate is sensitive to sample and budget.

At 200k alone, D3 zero gave +0.147 [−0.082,+0.389] development
and +0.150 [−0.060,+0.370] validation. The same sign survives
leaving out any one root. The decomposition differs, G/D of
+0.049/−0.098 and +0.187/+0.037. At 1M its means fell to −0.014
and −0.161. At 200k the existing D1 and D2 increments gave respectively
+0.157/+0.173 and +0.167/+0.177 across samples. These similarities
motivate a timed D3 zero screen at 10+0.1 against D2 300 only.
The samples overlap prior analyses. A similar proxy is no guarantee of
similar Elo and does not establish an optimum or justify adoption.

### D3 zero timed screen and independent budget study, 2026-12-21

The timed test in ~/fastchess/sprt-runs/g4-d3-0-vs-d2-300-20261221
compares D3 zero against D3 disabled with D1=250 and D2=300 fixed,
D4+ off and g4-1450-900-12. Its frozen fastchess.args specifies 10+0.1,
24 MiB, PartialRootResult and QSFrontierChecks enabled, rule-50 damping
and tablebases disabled, four concurrent games, seed 1596176603, up to
1,920 color-swapped pairs and normalized [0,2] SPRT with both errors .05.
No outcome assumed or settings adopted.

The [cloud protocol](cloud-10k/README.md) at 34e1adc is running separately.
Package chilo-fp-10k-20261221.tgz verified after FTP return, SHA256
b08b4c6d9108ec8e2b2c545e3318d3f28efac0a26ec8fdebfc605aeae4c5f7b1.
Local package under build/cloud-packages, source row hashes and exclusions
under build/fp-10k-stage-20261221/provenance.json. The initial PGN pool
gave only 5,961 eligible starts. Archived self-play supplied 11,291 eligible
starts. Sample one root per distinct start with legal full history,
3,334 openings and 3,333 each middle and end. Exclusions cover listed
prior starts and roots and current book starts. Transpositions elsewhere
in histories remain possible. This sample estimates a balanced phase mix.

All 10,000 histories replayed in Chilo. In a smoke comparison of three
roots × four lanes × three budgets all 36 completed traces matched the
old probe. Six partial decisions changed the move. This checks the
instrumentation only. A resumed smoke run recognized its saved root.
Each of 120,000 cold searches saves completed iterations and actual
decisions. Interrupted scores can be lower bounds. Never grade those
scores as exact or count partial iterations as full extra plies.

#### Frozen analysis and retrospective budget check

See [measurements, model equations, execution and validation](cloud-10k/analysis/README.md).
The paired 1M minus 200k change at D3 zero is −0.161 percentage points
on development and −0.312 on earlier validation. Both whole-root 95%
intervals include zero. Leaving out one root preserves the sign. On the
earlier nine validation cells, log-budget forecasts gave RMSE .122–.124
versus .145–.147 for budget-independent forecasts. The three margin
families were nearly tied. Confirm on fresh roots. Separate the effect
of interrupted decisions on both sides from the completed-iteration model.

#### D3 zero timed result, 2026-12-21

At 10+0.1 the test above ended at the cap in 07:59:40. D3 zero scored
1,195 wins, 1,525 draws and 1,120 losses, 1,957.5/3,840 (50.98%).
Elo +6.79 ± 8.20, normalized +9.10 ± 10.99, LOS 94.77%. Final LLR
+0.51 inside ±2.94. Inconclusive, no adoption. Frozen hashes verified,
lock free, log, autosave and PGN agree. All 1,920 rounds had identical
starts and swapped colors, all terminations normal. Pentanomial
[145,434,705,473,163].

Compare only the first annotated move by the side to move in each
starting FEN across each pair. Mean reported depth 8.323 vs 8.099
(+0.224, approximate paired 95% interval +0.202 to +0.247). Median
first-move nodes 212,336 vs 209,130. This supports checking 200k for
opening decisions. PartialRootResult is on, so reported depths may
include interrupted iterations. The old 200k completed-depth difference
(+0.211/+0.214) is numerically close. Samples and depth definitions
differ. This does not establish a causal Elo gain or a margin optimum.
