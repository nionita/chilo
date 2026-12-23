# D3 budget analysis plan, 21 December 2026

Frozen before inspecting the current timed outcome or the new sample.
The primary comparison is D3 zero vs disabled, with D1=250 D2=300,
at 200k Chilo nodes using the actual decision on all roots. Use Stockfish
16 at 1M nodes per restricted move and the sf16 WDL expectation at the
position ply, from the mover's perspective, in percentage points.
Mate scores map to 0 or 100. The 200k judge is a sensitivity check.
The 125k and 320k decisions and six completed budgets are secondary.
Cold searches only approximate timed play. No conversion to Elo.

## Measurements

For each root let U be independently judged utility. Let a and z be the
last fully completed control and candidate moves at the same cap, with
depths d and h. Let v be the control move at depth h. Let a' and z'
be the actual moves, including fallback to the completed move when needed.

- H = h − d and P = 1[v ≠ z].
- G = U(v) − U(a) measures the value of the change in completed depth.
- D = U(v) − U(z) measures signed same-depth damage.
- N = U(z) − U(a) = G − D.
- I = [U(z') − U(z)] − [U(a') − U(a)].
- Actual gain = U(z') − U(a') = G − D + I.

I is the differential effect of the decision policy. A shared improvement
cancels. Partial scores never enter U. Keep signed differences including
chance gains. Direct attribution is an accounting identity, not proof of
why a search changed. No clipping of losses, no equal-cost assumption
for opposite errors. Squared errors are for forecasts of aggregate means.

The import checks the expected archive digest, frozen manifest, member
sequence, contract and per-root checksums, exact lane/cap set, active
depths, legal root moves, monotone node counts and trace prefixes.
Use direct traces at 125/200/320k and completed nodes strictly below the
other caps (search.cpp stops at >= cap before accepting the last move).
Flag exact ties. No reconstructed partial results. The judge extends the
control when required, preserving all saved iterations, up to 100M nodes.
Keep every root for direct estimates. For fits and common-sample
decomposition omit entire roots with a depth-64 flag, exact cap tie or
incomplete attribution. Report counts and sensitivity to this restriction.
Compare G and D with fit-sample N, never subtract across changing samples.

## Forecasts and uncertainty

For each FP depth use the same family with separately fitted parameters.
Use the three enabled margins only. Off is a separate zero-utility
alternative. On development roots fit H and P means separately using

- linear least squares in margin m with predictions floored at zero,
- a(b) exp(−m/s),
- a(b)/(1+m/s).

The nonlinear shapes use nonnegative amplitudes per budget and one scale
per response over budgets, minimizing squared error on 121 log-spaced
scales 10–10,000. For each budget regress mean G on mean H and mean D on
mean P through zero across margins. Fitted completed gain equals k Ĥ − c P̂.
These coefficients describe averages and can be negative. Smooth those
predictions over budgets separately per margin with either a constant or
an intercept and log(b/200k). Add independently smoothed development I
at direct caps only. The actual forecasts therefore use measured I at
training budgets. There is no extrapolation to unobserved margins.
Use exponential with log budget as the prespecified working model,
inverse and linear as sensitivity checks. Three margins provide little
resolution for choosing a continuous optimum.

Report equally weighted validation-cell RMSE and MAE separately for
completed and actual forecasts. Compare with zero and budget-constant
forecasts. Resample whole roots within phases 4,000 times independently
in each split, jointly over lanes and budgets. Refit on development only.
Report pointwise percentile intervals, paired RMSE differences and
frequencies of best measured settings including off (ties favor first).
These frequencies measure selection instability. They are not posterior
win probabilities. Validation comparisons across models are exploratory.
A future test on another FP depth needs a compatible incremental control
and fresh validation before claiming a universal family.

## Execution

Use the topic checkout scripts and the original build directory. Use
Python 3.11+ with project chess and numpy. Replace RETURN and SHA with
the actual returned archive path and separately supplied digest.

```bash
R=/home/nicu/Sources/chilo
cd "$R/.worktrees/futility-root-distance/experiments/cloud-10k/analysis"
export PATH="$R/.venv/bin:$PATH" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
P="$R/build/cloud-packages/chilo-fp-10k-20261221"
H="$R/build/futility-results-20261221"
O="$R/build/fp-10k-analysis-20261221"
python -B -m unittest -v
python -B prior.py "$H"
python -B pipeline.py ingest "$P" "$RETURN" "$SHA" "$O"
```

Ingest creates a fresh directory, a verified queue and receipt. Its move
count excludes new choices discovered by extensions. Only the next command
starts engines. Run after the timed match and explicit authorization.
It uses one worker, Stockfish Threads=1, Hash=64, ucinewgame before each
restricted search, full history, two judge budgets, and deduplication
within each root. Touch "$O/STOP" for a pause between roots. Remove the
marker after exit and repeat the same command to resume. Completed roots
are atomically saved and checksummed. Keep the executable inputs and
pipeline revision unchanged.

```bash
nohup python -Bu pipeline.py judge "$P" "$H" "$O" >> "$O/judge.log" 2>&1 </dev/null &
tail -f "$O/judge.log"
# Once complete
python -B model.py "$O" > "$O/model.log"
```

## Retrospective check on earlier data

prior.py verified saved row and label hashes and reproduced the earlier
200k/500k/1M direct means. For the paired 1M minus 200k change, using a
1M judge, the pointwise whole-root bootstrap results in percentage points
are as follows. No new searches were used.

| D3 | Development (2,000) | Validation (1,200) |
|---|---:|---:|
| 0 | −0.161 [−0.452, +0.128] | −0.312 [−0.623, +0.003] |
| 174 | +0.016 [−0.229, +0.263] | −0.325 [−0.583, −0.078] |
| 750 | +0.005 [−0.220, +0.244] | −0.044 [−0.219, +0.132] |

For zero, only 310 and 167 roots respectively changed relative utility.
Deleting any one root leaves means between −0.186 and −0.119, and
−0.353 and −0.239. Excluding ceiling roots gives −0.161 and −0.312.
A few influential positions together could still matter. The effect for
174 fails to replicate across splits. The samples have already been used.

| Completed forecast | Constant RMSE / MAE | Log budget RMSE / MAE |
|---|---:|---:|
| Linear | .14652 / .10525 | .12403 / .08949 |
| Exponential | .14570 / .10358 | .12263 / .08843 |
| Inverse | .14515 / .10281 | .12221 / .08744 |

Development fits used 1,996 roots and validation used 1,199 with full
attribution and no ceiling. Zero forecast RMSE was .14109. The exponential
log model predicted +.078, +.011 and −.039 at D3 zero, capturing the
direction but underestimating the observed swing. Budget dependence is
worth testing. The three shapes remain hard to distinguish. This older
sample has no partial decisions and cannot estimate I.

## Local return and six-worker run, 21 December 2026

The archive ~/Tune/futility/cloud-10k/chilo-fp-10k-20261221-results.tgz
matched b7da07ede4ebe90750266ae0698489e178c17dc818b274a2b36418f8e80256e9.
All 120,000 searches verified. The initial queue has 7,926 moves across
3,271 roots and 3,051 control extensions. Two roots reached depth 64
and two others had boundary ties. At 200k the D3 zero completed depth
gain was 0.185 dev and 0.198 validation. Across both splits move changes
were 12.69% completed and 13.63% actual. Utility awaits independent labels.

The operator approved six workers. The active run uses parallel.py in
place of the serial judge command above, with the original pipeline,
receipt and queue. Each worker runs at most one engine at once. All
workers share the serial runner lock. A paused copy verified the first
18 saved roots, including eight moves at both judge budgets.
Monitor with tail -f "$O/judge.log". After exit and removal of any STOP
marker, resume the frozen copy using the following command.

```bash
nohup setsid bash "$O/runner/start.sh" >> "$O/judge.log" 2>&1 </dev/null &
```

## Local Stockfish results, 21 December 2026

Finished at 19:37:36 after about 89 minutes. All 10,000 checksummed
records loaded, 8,215 distinct root/move labels at both judge budgets,
no short controls. Run model.py "$O" and depth_check.py "$O" for the
frozen report and exploratory diagnostics (model.log and depth-check.log).
Fits include 5,998 development and 3,998 validation roots. Each split
omits one ceiling and one exact boundary tie for fits only.

At 200k Chilo nodes with actual decisions and the 1M judge, expected-score
gain over D3 disabled in percentage points with pointwise 95% intervals:

| D3 | Development | Validation |
|---|---:|---:|
| 0 | +.085 [−.040,+.204] | +.066 [−.051,+.180] |
| 174 | −.074 [−.154,+.005] | +.033 [−.046,+.118] |
| 750 | −.052 [−.101,−.002] | +.067 [−.005,+.140] |

For zero the 200k judge gave +.085 and +.080. Deleting any one root
kept the means positive. Only 498 and 350 roots changed utility.
The paired validation differences zero minus 174 and 750 are +.033
[−.077,+.138] and −.001 [−.121,+.116]. No reliable margin ranking.
G/D were +.061/−.033 and +.138/+.079 on fitted roots. The all-root
partial effect I was −.009 [−.091,+.066] and +.007 [−.075,+.095].
Net direction agrees with the capped timed result. The components
do not replicate precisely. Neither measurement establishes adoption.

Actual 320k minus 125k for zero was +.120 [−.025,+.263] on development
and −.112 [−.270,+.049] on validation. The exponential log forecast
picked zero at 200k in 52.5% of bootstrap fits. Held-out RMSE for
completed/actual decisions was .06176/.06337 vs constant .04012/.04949
and zero forecast .05911/.04831. Log minus constant RMSE intervals
include zero. Linear and inverse gave similar results. The retrospective
log advantage did not repeat over this narrower range.

Exploratory grouping by D2 completed depth across 125/200/320k, with
one mean per root per bin, gives D3 zero extra plies of .295/.291
(dev/val) at depth <=7, .173/.164 at 8, .117/.131 at 9 and .071/.071
at 10+. All actual gain intervals include zero. Conditioning on control
depth selects for position difficulty and also uses the subtracted term
of the depth difference. A root may enter several bins. Do not infer a
causal slope or deploy a dynamic policy. Compare the same roots at the
deeper assigned budget before fitting a depth rule.

## Adjacent D2 decisions, 2026-12-21

Started 20:03 local time under build/fp-adjacent-20261221. Use the
original D2 control traces including verified extensions. Compare every
available adjacent pair of completed depths 4 through 12, retaining
unchanged choices with zero gain. Of 10,000 verified roots, 3,134 need
additional evaluation for 5,646 distinct root/move combinations. Reuse
the earlier scores and keep supplementary records separate. Two workers,
one Stockfish 16 thread each, 64 MiB per process, 200k and 1M nodes per
restricted move. Report coverage by transition and split. Deeper pairs
select easier or extended roots. Check common-root and odd/even effects
before interpreting signed gains as the value of depth.

From the run directory follow judge.log. Touch STOP to pause between
roots. After exit and removal of STOP, use the same frozen launcher to
resume. It validates the manifest and completed checksums under a lock.

```bash
nohup setsid bash runner/start.sh >>judge.log 2>&1 </dev/null &
tail -f judge.log
```

### Adjacent results on 21 December

Finished at 21:53:04. All 5,646 supplementary move pairs verified,
zero pending. Run python -B adjacent_report.py with the absolute
build/fp-adjacent-20261221 directory. See adjacent.log there for
split estimates, sensitivity to the 200k judge, leave-one-out ranges
and 4,000 phase-stratified whole-root bootstrap draws. Units are
expected-score percentage points per extra D2 control ply at the 1M
judge. Include unchanged moves at zero. These retrospective diagnostics
use previously examined samples.

| Step | Roots | Changes | Gain [pointwise 95%] |
|---|---:|---:|---:|
|4–5|10000|2525|.504 [.342,.671]|
|5–6|9993|2155|.497 [.359,.641]|
|6–7|9880|1880|.379 [.260,.496]|
|7–8|9032|1358|.244 [.143,.351]|
|8–9|6236|654|.145 [.049,.244]|
|9–10|3134|241|.109 [−.023,.240]|
|10–11|1517|91|.036 [−.024,.118]|
|11–12|828|33|.086 [−.001,.232]|

On 3,134 common roots through depth 10 the average per ply fell from
.3695 (4–6) to .0940 (8–10), paired change −.275 [−.444,−.117].
Both splits declined, though validation alone includes zero. Odd minus
even starting depth +.032 [−.141,.198]. Change rates fell from 20.2%
to 7.7% in this subset. Conditional magnitudes varied irregularly.
Depth coverage depends on position difficulty and control extensions.

For starts 4–9, define P as move-change rate, A as mean absolute
utility change given a move change, B as total signed divided by total
absolute change. Mean gain = P A B. With all available roots, pooled
B is .2883 development and .2872 validation. Using development P and A
by depth and one pooled development B gave equal-cell validation RMSE
.0834 vs linear .0939, exponential .0961, inverse .1144 and constant
.1935. This exploratory fit uses six measured P A values and predicts
no unseen depths. On common roots B differs (.381 vs .291). Check on
deeper data before extrapolation. Estimate gains conditional on the
actual depth transitions induced by pruning before using this for D3.

## Local D3 margin grid, 21 December 2026

Started at 22:10 under build/fp-margin-grid-20261221. Keep the 6,000/4,000
split and original histories. Freeze D1 250 D2 300, D4+ disabled. Add
D3 50/100/300/450/600 to off/0/174/750. Three workers each run one
engine at a time. Cold 320k searches use the original package probe,
24 MiB, partial decisions enabled. Pilot replay matched all four older
settings on the first root. Three saved pilot rows passed full resume.
No direct 125k or 200k partial results exist for new margins.

grid_inputs.py verifies the cloud archive and prior results, freezing
13,861 known root/move keys and old traces. The old comparisons need
231 additional labels at equal depths 4–12. grid.py also judges any
missing moves from the new traces at those depths, completed budget
grid, matched D2 control depths and actual 320k decisions. Only extend
the D2 control if necessary, with prefix verification and a 100M cap.
Stockfish 16 uses the same restricted 200k and 1M budgets as before.
Keep all source labels, including fp-adjacent-20261221, for analysis.

Use paired whole-root uncertainty for H and signed damage P A B.
Explore linear, exponential, inverse and stretched exponential shapes
on development only. Withhold one enabled margin at a time and compare
prediction errors, keeping off separate. Check severity among changed
moves and depth coverage. The prior four settings have already been
examined on validation, so this is not wholly fresh confirmation.

The frozen runner contains grid.py, grid_inputs.py, pipeline.py,
adjacent.py, the original cloud run.py and grid_start.sh as start.sh.
From the run directory, tail -f progress.log. Touch STOP to drain active
workers. After exit remove the marker and use the same command to resume.
The lock excludes duplicates. Retain the original receipt and SHA256SUMS.

```bash
nohup setsid bash runner/start.sh >>progress.log 2>&1 </dev/null &
```

### Grid results, 22 December 2026

Finished at 00:02:59. The frozen launcher --check verified 10,000
records, 630 extra labels and zero pending. No short attribution.
Run grid_report.py with the absolute build/fp-margin-grid-20261221
directory to regenerate grid.log. H is completed plies gained at 320k.
P is disagreement with D2 at the candidate's completed depth. A is the
mean absolute utility difference among those disagreements. Actual
gain includes partial decisions vs D2 at 320k. Units are Stockfish 16
1M expected-score percentage points. Pointwise 95% intervals resample
whole roots within phases 4,000 times. All-root summaries are descriptive.

| D3 | H | P % | A | Actual dev | Actual val | Pooled actual [95%] |
|---|---:|---:|---:|---:|---:|---:|
|0|.202|12.99|4.98|+.075|−.079|+.013 [−.071,+.100]|
|50|.170|9.65|4.92|+.060|+.047|+.055 [−.023,+.136]|
|100|.150|8.02|5.07|+.085|−.026|+.040 [−.035,+.116]|
|174|.128|6.92|4.53|+.035|−.036|+.007 [−.059,+.074]|
|300|.104|6.24|4.48|+.066|−.071|+.011 [−.053,+.074]|
|450|.087|5.39|4.64|+.066|−.074|+.010 [−.052,+.070]|
|600|.070|4.59|4.50|+.090|−.048|+.034 [−.024,+.092]|
|750|.052|3.49|4.30|+.050|−.048|+.011 [−.041,+.062]|

Paired 50 minus zero was −.015 development and +.126 validation,
pooled +.041 [−.034,+.117]. No multiplicity correction or adoption.
A750 minus A0 was −.68 [−1.67,+.37], opposite signs across splits.
A measures both directions. Signed damage remains noisy.

Development fits at 320k give H=.20233/(1+m/288.4) and
P=.12463 exp(−(m/524.8)^.525). Leave one margin out on development,
predict that margin on validation, and aggregate over eight omissions.
Inverse H RMSE .00866 vs stretched exponential .00854. Stretched P
RMSE .00512 vs inverse .01436. The completed gain forecast uses
G/H and D/P ratios of sums from the other seven margins. All four
families gave RMSE .061–.063 vs .035 predicting zero at 320k.
Averaging over the six completed caps improves inverse RMSE to .0255
vs .0506 predicting zero, but stretched P no longer wins. No general
choice of family yet.

On 8,249 identical roots with every lane reaching depth 8, D3 zero
disagreement with D2 rises from 5.53% to 8.24% to 10.04% at depths
6,7,8. For margin 50 it rises from 2.65% to 4.55% to 6.80%.
More opportunities to prune and search-order effects can accumulate.
These are whole searches, not propagation rates for one injected cut.
Check deeper paired traces before extrapolating or testing a dynamic rule.

## 6M judge sensitivity, 22 December 2026

Started 00:14 local time in build/fp-judge6m-20261222. deep_queue.py
verified the margin grid and prior labels. Take the union of both moves
in each D2 vs D3 disagreement at the same completed depth 4–12 for
each available candidate trace and corresponding D2 reference, including
verified control extensions. All eight margins contribute. This gives
7,098 distinct root/move searches on 2,958 roots. Both previous labels
exist for every move. No new Chilo searches. Three independent workers
use the pinned Stockfish 16 helper, full history, one thread, 64 MiB
and 6M nodes per restricted move. Each result is checked and saved
atomically. The runner directory holds deep_queue.py, judge6m.py,
judge6m_start.sh as start.sh, adjacent.py and pipeline.py, pinned along
with queue.json by SHA256SUMS. Original evidence remains unchanged.

From the run directory follow progress.log with tail -f. Touch STOP to
drain active searches. After exit remove the marker and repeat the
launch command. The lock prevents duplicate workers. Use --check after
exit to verify checkpoints without launching searches.

```bash
nohup setsid bash runner/start.sh >>progress.log 2>&1 </dev/null &
```

Compare signed and absolute differences, ties and sign reversals for
the same disagreements at 200k, 1M and 6M. Cluster by root over all
margins and depths. Treat the three judges as correlated estimates.
The deepest search remains a proxy. Preserve the full coverage counts
when computing unconditional move-change rates.

### Pre-6M diagnostic of signed imbalance, 22 December

Run imbalance.py with the absolute fp-judge6m-20261222 run directory.
Only queue.json is read there. The optional observer in deep_queue.py
leaves selection unchanged, verified by identical serialized queue.
Use U(D2) minus U(D3) at equal completed depth in expected-score points.
B is summed signed difference divided by summed absolute difference.
Count every depth/margin disagreement including repeated pairs. Cluster
4,000 bootstrap replicates by full root within phase and split.
These bands are exploratory. Confirm judge sensitivity on the same
events at 6M and depth generalization separately on fresh data.

| Completed depth | Events | B 200k | B 1M [pointwise 95%] |
|---|---:|---:|---:|
|4–6|2538|.343|.342 [.175,.495]|
|7–9|9177|−.0005|−.001 [−.117,.114]|
|10–12|2330|−.003|−.137 [−.425,.204]|
|All|14045|.083|.073 [−.024,.170]|

At 1M the first two bands differ by .343 [.142,.531]. Depths 5 and 6
drive the first band. At 4 only 125 disagreements occur. Counting each
ordered pair once per root and depth gives .231 vs .015. Removing the
ten largest absolute-mass roots per band gives .196 vs .002. Restricting
to roots with disagreements in both bands gives .389 vs .168, indicating
composition matters. Margin zero alone gives .237 vs −.013.
The 1M difference between margins 0 and 750 across depths is .091
[−.140,.316]. Do not identify remaining FP depth with root iteration
depth or infer a discontinuity. Try a smooth depth-dependent imbalance
before fitting extra margin dependence.

Across judges 1,232 of 7,606 comparisons nonzero at both reverse sign.
Pooled conditional absolute difference falls from 4.598 to 4.439,
signed from .384 to .326. Paired change in B −.010 [−.054,.032].
No evidence yet for a simple correction for reference noise. Repeated
judges on these moves cannot independently validate a pruning policy.

### Historical D1–D3 transfer check, 22 December

Run cross_depth.py with the primary build directory as argument.
This reads the historical 3,200-root sample only. See cross-depth.log
in build/fp-judge6m-20261222. The D1 250 vs off, D2 300 vs D1 250,
D3 zero vs D2 300 traces have respectively 50, 1,328 and 2,282
disagreements through depth 10. The shallow comparisons lack 268
distinct move labels on 229 roots. D1 250 alone is too sparse to
establish a decay curve. No imputation or new searches.

Instead use zero at the added FP level for all three comparisons,
holding shallower controls fixed. Compare each candidate at its completed
depth against the control at that same depth for 200k, 500k and 1M
Chilo nodes. Retain 3,192 roots with all nine comparisons available.
B is signed over absolute summed utility difference. Predict validation
B for each FP level r and candidate depth d in 8–10 using pooled
development observations of the other two levels k. Select their
depth d for depth alignment, d+k−r for estimated distance alignment,
or pool 7–11 for the constant benchmark. Equal weight across nine
target cells. Resample whole roots by split and phase 4,000 times.

| Judge and weighting | Depth RMSE | Distance RMSE | Constant RMSE |
|---|---:|---:|---:|
|200k per budget|.305|.165|.255|
|1M per budget|.329|.255|.276|
|1M unique root/level/depth|.314|.256|.235|

At 1M distance minus depth RMSE is −.074 [−.171,+.098]. For targets
8–9 only, distance .248 vs depth .330 and constant .227. No reliable
advantage over a constant. Pooled 1M B at 7–8 vs 9–10 is .123 vs
.159 for D1, .228 vs .060 for D2, .125 vs .158 for D3. The decline
does not replicate uniformly. This historical exploratory comparison
does not resolve the earlier 4–6 vs 7–9 effect. Node caps select
positions and the deepest adjusted training cells can be sparse.
d−r is a proxy for distance, since extensions, reductions and multiple
cuts alter the actual ply. No universal decay rate established.

### Completed 6M judge sensitivity, 22 December

The runner finished 07:41:44. All 7,098 move checkpoints verified.
Run imbalance.py with the absolute fp-judge6m-20261222 directory and
--deep for imbalance6m.log. This checks the source queue, rejoins the
same 14,045 depth/margin disagreements and uses the original paired
4,000 phase/split-stratified whole-root bootstrap. Positive B means
greater total deterioration than improvement in sf16 expected score.

| Completed depth | 200k B | 1M B | 6M B [pointwise 95%] |
|---|---:|---:|---:|
|4–6|.343|.342|.300 [.123,.463]|
|7–9|−.0005|−.001|.020 [−.095,.137]|
|10–12|−.003|−.137|.030 [−.330,.409]|
|All|.083|.073|.096 [−.0004,.194]|

The 6M early minus middle difference is .280 [.075,.475]. Deduplicating
ordered move pairs per root/depth gives .204 vs .013. Removing the ten
largest absolute-mass roots per band gives .206 vs .020. Among roots
with disagreements in both bands it is .404 vs .217, so selection
matters. Depths 5 and 6 give .307 and .311. No universal breakpoint
follows. Margin zero minus 750 B was .012 [−.217,.240].
At depths 11 and 12 endgame-1048 alone contributes 36.6% and 48.5%
of absolute mass. D2 switches from g8c4 (+29 cp) to g8e6 (+653 cp),
reversing the direction of disagreements. Both exact scores report
at least 6M nodes. Avoid fitting the sparse tail as precise means.

From 1M to 6M conditional absolute severity changes from 4.439 to
4.355 points (delta −.084 [−.243,.073]), signed damage .326 to .417
and B delta +.023 [−.016,.060]. Signs reverse on 980/6,927 nonzero
comparisons. The last exact PV reported fewer than 6M nodes for 2,154
moves, below 5.4M for 1,888. Final total nodes were not logged separately.
Restricting to both scores at >=5.4M gives .465 vs −.009 for the first
two bands, a selected subset. Keep all labels for primary comparisons.
The reference change tests sensitivity on existing data, not independent
replication. Retain the 1M judge for comparability and use 6M as a check.

## Local shallow incremental comparison, 22 December 2026

Use build/fp-shallow-20261222. At each completed iteration 3 through
9 compare FP off vs D1 zero, D1 250 vs D1 250 + D2 zero, and D1 250
+ D2 300 vs the same with D3 zero. Deeper FP disabled. Replay full
histories. Keep unchanged moves at zero in unconditional estimates.
Estimate B by summing signed control-minus-candidate utility and dividing
by summed absolute changes. Report undefined ratios when denominator
is zero. Compare depth d and nominal distance d−r on identical targets,
including a constant benchmark. Resample whole roots by split and phase.
Extensions and reductions prevent interpreting d−r as exact ply.
The D3 subset already studied is reused, not fresh validation.

shallow_probe.cpp only widens the accepted FP levels of the frozen probe.
Use as probe.cpp with the parent compile.sh and verified historical
objects. shallow_inputs.py collects 10,000 rows and 14,491 cached 1M
labels with original splits and traces. Use the same verified Stockfish
16, one thread and 64 MiB per worker, 1M nodes per missing move.
Six workers, cold Chilo searches to depth 9 with a 100M safeguard per
search. Record short traces explicitly. Reuse 6,390 complete D2 and
5,905 D3 traces except for parity replays on the first three roots.
Require exact prefix equality for every extension. Preserve pilot rows.
From the run directory follow progress.log. Touch STOP to drain workers.
After exit remove STOP and repeat the same launch command. The lock
excludes duplicate runs and completed records are verified on restart.

```bash
nohup setsid bash start.sh >>progress.log 2>&1 </dev/null &
tail -f progress.log
```

Pilot completed 36 roots in 39.9 seconds with 16 new labels and no
short control. Full run started at 08:05 local time and verified all
36 checkpoints. Initial projection about three hours, subject to the
distribution of position difficulty and new moves.

### Shallow completion and deep cloud return, 22 December

Local full run finished 10:41:25 with 10,000 verified roots, 4,698 new
labels and no short traces. Run shallow_report.py with the absolute
build/fp-shallow-20261222 path. See shallow.log. At each incremental
level r, compare magnitude imbalance B at completed iterations d with
nominal distance d−r in 2–3 versus 4–5. Positive differences indicate
more systematic loss closer to root. Pointwise 95% intervals use 4,000
paired root resamples within split and phase.

| Level | Early d | Later d | Early B minus later B |
|---|---|---|---:|
|D1|3–4|5–6|.122 [−.006,.255]|
|D2|4–5|6–7|.029 [−.103,.166]|
|D3|5–6|7–8|.246 [.085,.409]|

D3 minus D2 contrast .217 [.019,.426], D3 minus D1 .124 [−.101,.345].
D3 depth 3 has no disagreements, so B is undefined. These exploratory
comparisons include previously used roots. For each held-out level and
iteration 5–7 predict validation B from the other two development levels
using a pooled constant over 3–9, same d, or same d−r. Equal-cell RMSE
.104, .108 and .114 respectively. Distance minus depth .006 [−.072,.075].
No evidence to adopt a common distance-only rule. Multiple cuts, LMR
and extensions make nominal distance an approximation.

Cloud archive ~/Tune/futility/cloud-10k/chilo-fp-deep-20261221-results.tgz
verified SHA256 c03d2dbf97af613a104aab3d803641f83c4afabac1f4ba5c4d41a96b206df245.
Run deep_return.py with the primary build path and a fresh output directory.
Existing build/fp-deep-analysis-20261222/queue SHA256
107ef9a439eaf4d67765d36aedb3790cbfdccb2ef09045b27ba2e5a34bbdc838.
All 40,000 1.28M searches matched saved 320k prefixes. Two depth-limit
roots, no exact ties on the deep grid. D2 depth 8.878 to 10.784.
Paired changes in extra completed plies from 320k to 1.28M:

| D3 | 320k | 1.28M | Change [95%] |
|---|---:|---:|---:|
|0|.2016|.2365|.0349 [.0186,.0505]|
|174|.1282|.1671|.0389 [.0249,.0529]|
|750|.0518|.0699|.0181 [.0065,.0294]|

Removing ceiling roots leaves the same changes to four decimals.
Grouping by observed control depth cannot establish the effect of
increasing the node cap on the same positions. Direct 1.28M decisions
need 749 missing Stockfish 1M labels. Inventory of completed grid,
actual decisions, equal and adjacent depths 4–12 needs 1,021 known
missing labels including those 749. Extend 3,592 D2 controls, verify
prefixes and recompute missing moves before scoring. No deep utility
claims until then. Keep 6M sensitivity labels separate.

### Deep local completion, 22 December 2026

Started 14:22 local time in build/fp-deep-analysis-20261222. Deep queue
hash as above. The six-worker runner deep_complete.py verified 19,189
cached 1M scores from the shallow run and its ancestors. Extend 3,592
D2 references to the deepest candidate iteration with the frozen
cloud-10k probe, exact prefix agreement and 100M safeguard. Preserve
short references and report missing attribution separately. Start with
1,021 missing moves and recalculate after each extension. Only new moves
are scored with Stockfish 16, 1M nodes each, one thread and 64 MiB with
the original full history. Use records alongside queue and the frozen
shallow inputs and scores. The 6M experiment stays separate.

Follow progress.log in the run directory. Touch STOP to drain workers.
After exit clear the marker and repeat the original detached command.
The lock prevents duplicates and start.sh --check validates saved records
when idle. The frozen launcher is deep_start.sh copied as start.sh.

```bash
nohup setsid bash start.sh >>progress.log 2>&1 </dev/null &
tail -f progress.log
```

### Deep local results, 22 December

Completed at 15:01:29. All 10,000 records verified, 1,135 new 1M
labels. At the 100M safeguard endgame-1746 completed 19/20 and
endgame-3243 25/29. Use all direct results. Exclude both short controls
and two depth-limit roots from the common attribution sample (9,996).
Fixed-depth comparisons include roots with the required iterations.

Run forecast.py on build/fp-10k-analysis-20261221 to produce forecast.json
in build/fp-deep-analysis-20261222. It uses 5,998 shallow development
roots only and was frozen before calculating deep validation utilities.
Run deep_report.py on the latter directory. Use final.log, superseding
the preliminary deep.log with a corrected fixed-depth move indicator.
Paired whole-root bootstrap, 4,000 draws within phase and split.
Actual utility is Stockfish 16 expected-score gain in percentage points
vs D2 including partial decisions, pointwise 95% intervals.

| D3 | 320k pooled | 1.28M dev / val | 1.28M pooled | Paired increase |
|---|---:|---:|---:|---:|
|0|+.013|+.057 / +.113|+.079 [−.002,.163]|+.066 [−.051,.187]|
|174|+.007|−.011 / +.000|−.006 [−.080,.066]|−.013 [−.109,.083]|
|750|+.011|−.058 / +.133|+.019 [−.046,.085]|+.008 [−.070,.088]|

At 1.28M zero minus 174 is +.085 [.010,.161] and zero minus 750
+.060 [−.021,.141]. No multiplicity adjustment. D3 zero G/D at
320k are .112/.044 and at 1.28M .091/.006. Both paired changes have
intervals spanning zero. Differential partial effect at 1.28M is
−.006 [−.049,.037]. Across three validation margins actual RMSE
is .1053 for exponential log, .0926 exponential constant and .1009
zero forecast. No evidence for extrapolating a log-budget rule.

D3 zero B at equal depths 4–6, 7–9, 10–12 is .237 [.100,.367],
−.014 [−.113,.082], −.092 [−.222,.041]. Bands use common available
lanes at each depth. Depths 5–6 give 493 and 633 disagreements.
For 750 only 4 and 39 events, so avoid interpreting its high early B
as a precise margin effect. Deeper disagreement does not establish
systematic loss. At equal root coverage through depth 12 (3,134 roots),
the average value per D2 ply falls from .380 over 4–6 to .066 over
10–12, paired change −.314 [−.467,−.162]. This subset favors roots
reaching depth 12. Wait for the five additional deep settings before
choosing a margin. The operator reported that cloud run started.

## D3 component forecasts frozen 2026-12-22

Before reading the five extra deep lanes, reproduce from this directory
with the project Python and BUILD pointing to the main checkout's build directory.

```sh
mkdir -p "$BUILD/fp-model-20261222"
python component_data.py "$BUILD"
OPENBLAS_NUM_THREADS=1 python component_fit.py "$BUILD/fp-model-20261222"
cmp predictions-1280k.json "$BUILD/fp-model-20261222/predictions.json"
```

The join checks root order, splits and the three common 320k lanes.
Exclude four flagged roots throughout except when reproducing the original
320k curves. Fit 5,998 development roots and score 3,998 validation roots.
Cells share roots and search prefixes. Validation has been inspected before,
so these comparisons are exploratory. Each cell has equal weight in RMSE.

Let x be mean completed D2 control depth on development roots minus 9
(range of mean depths 7.32–10.78), m the D3 margin. Fit amplitudes at zero
and least squares scales at 0/174/750 per cap. Then regress amplitudes
and log P scale on x, averaging H scale across caps. Working curves are

    H = (.20550 + .02021 x) / (1 + m/294.04)
    P = (.12453 + .01571 x) exp(−sqrt(m / (428.58 exp(.63834 x))))

H is mean extra completed plies. P is the probability of a different
move from D2 at the depth achieved by D3. These are population curves.
Depth and node budget covary. No per-position depth policy follows yet.

| Validation RMSE | Constant | Linear amplitude | Also linear scale | Also log-linear scale |
|---|---:|---:|---:|---:|
| H deeper | .03212 | .01264 | .01432 | .01421 |
| P deeper | .04138 | .02439 | .00758 | .00804 |
| H omitted | .01386 | .01174 | .01313 | .01318 |
| P omitted | .02051 | .01184 | .01438 | .00791 |

Deeper uses six shallow budgets to forecast the next six at three anchors
given control depth. Omitted fits all 12 budgets at anchors and scores
five other margins at six shallow budgets. Last two columns are alternatives.
With separate per-cap fits, stretched exponentials give .01305/.00688
on omitted H/P versus inverse H .01363 and square-root exponential P .00696.

### Expected score in percentage points

Completed gain N = G − D. G values the change of depth using D2 moves,
D is signed damage at equal depth. On the 36 anchor cells use ratios
k = sum G / sum H, A = sum |D| / sum P, B = sum D / sum |D|.
Thus D is modelled as P A B. Phase-stratified whole-root bootstrap
with 4,000 draws gives pointwise 95% intervals.

| Split | k | A | B |
|---|---:|---:|---:|
| dev | .461 [.308,.615] | 5.00 | .111 [.006,.215] |
| val | .263 [.120,.411] | 4.20 | −.059 [−.182,.074] |

The D2 adjacent value V(d) = .51658 exp(−.168 (d−4)) for d to d+1
has validation RMSE .1362 across eight depth means with varying coverage,
similar to linear .1358 and below flat .2263. Summing V over observed
signed transitions on validation, clipped to depths 4–12 (6.2% outside),
gives G RMSE .0545 at anchors versus .0561 using V(mean depth) H.
The former requires observed transitions. At 320k zero the excess G over
that sum is +.119 [.031,.212] dev but −.020 [−.105,.064] val.
Intervals condition on the fitted V. No reliable selection correction yet.

Using per-cap inverse H and square-root exponential P from development
anchors, validation N RMSE is as follows.

| Cells | VH − PAB | kH − PAB | VH | kH | Zero |
|---|---:|---:|---:|---:|---:|
| 36 anchors | .09182 | .06834 | .06204 | .05953 | .07824 |
| 30 omitted | .05873 | .04335 | .04160 | .03701 | .06020 |

Use kH as a provisional benchmark. Shrinking B to zero helped prediction
here. This does not establish zero damage or an optimal margin.

### Prospective comparison at 1.28M

[predictions-1280k.json](predictions-1280k.json) freezes margins
50/100/300/450/600 in order. Compare trends above with original 320k
shapes rescaled at deep zero and deep anchor refits. Parameter order
is amplitude, scale, exponent. Stretched P refits both scale and power
from only two nonzero anchors. Also score the fixed square-root power.
At 600 the transfer and refit predict 5.03% and 7.50% disagreement.

Utility forecasts use refitted inverse H and fixed-power P. gain_V and
gain_k subtract PAB, gain_k_B0 uses kH alone. Assume zero differential
partial effect for actual forecasts. For the paired change in actual
50 minus zero from 320k to 1.28M, subtract the observed dev contrast
−.01518 from the predicted deep contrast. VH − PAB predicts +.02450
and kH +.00079. These are point forecasts. Follow ../deep/grid.md for
paired intervals and comparisons on return. No Elo inference or adoption.

## Repeating the D3 fits with another NNUE

Use a fresh directory per net. The dated component_data.py loader and
historical package hashes belong to g4-1450-900-12. Preserve them.
component_import.py accepts a canonical export from a verified run and
feeds the same fitter without those dated paths or the 10k size assumption.

1. Hash the weights actually loaded. Freeze the source, compiler flags,
   probe hash, search options, cold reset, 24 MiB hash, NNUE piece values,
   QS settings and D1/D2 in a profile manifest. For an isolated net test
   retain the old profile (250/300). For a net-specific calibration repeat
   piece valuation and lower-depth selection first and record changed
   settings as a separate experiment. Disable D4+. Repeat all Chilo
   searches including D2 control. Never transfer its depths or decisions.
2. Freeze the ordered root manifest with start FEN, complete history,
   reconstructed FEN, ply, phase and dev/val split. Reuse identical roots
   for a paired comparison. Reserve fresh opening groups for confirmation.
   Follow ../README.md for sampling and trace semantics. For **each** root
   run cold off and D3 0/50/100/174/300/450/600/750 at 320k, then off and
   0/174/750 at 1.28M. Use direct decisions at both caps. Reconstruct only
   completed iterations below intermediate caps. Verify legal moves, lane
   identity, prefix equality, node limits and exact ties upstream. Record
   exclusions including ceiling hits and incomplete references by split.
   Keep the five additional deep lanes sealed until forecasts are frozen.
3. Extend the D2 trace through the largest candidate depth with prefix
   parity. Freeze judge executable, options, restricted-move protocol,
   1M nodes, sf16 mapping and Python dependencies. Score every distinct
   move required by a nontrivial comparison. Reuse labels only under the
   identical history, move and judge contract. Keep raw records and receipts.
4. Export eligible roots as traces.jsonl, one object per line. Include
   id, phase, split (dev or val), net (weights SHA256), utility (UCI move
   to mover expected score 0–100), ref (D2 UCI moves starting at depth 1),
   shallow and deep (ordered lists of lanes above, off first). Each lane
   has lane ("off" or integer margin), trace (ordered [nodes,move,score]
   triples) and decision ([depth,move,score]). If shallow-only margins
   require a longer reference, extended_ref holds the full prefix-preserving
   move list. Keep ref for adjacent and fixed-depth coverage of deep lanes.
   Supply contract.json with net, profile, roots, judge and traces as SHA256
   strings of weights, three manifests and JSONL respectively. Verify the
   source hashes before export. The importer checks the JSONL digest and
   net tags and carries manifest hashes forward, without authenticating
   the source binaries. Archive exclusions alongside the manifests.
5. In this analysis directory with the project Python run

```sh
python component_import.py "$RUN"
OPENBLAS_NUM_THREADS=1 python -Werror::RuntimeWarning component_fit.py "$RUN" > "$RUN/fit.log"
```

Record Python, NumPy and python-chess versions and hash panel.npz,
predictions.json and fit.log. Check coverage at depths 4–12, positive
denominators and scale-grid boundaries before interpreting fits. Use the
same margin grid for comparability. A rescaled grid requires a new design.
The portable path excludes flagged roots before all fits. Historical
320k transfer alone used all original dev roots including flagged cases.

Refit amplitudes, scales, V, k, A and B on development for each net.
Compare held-out errors to the constants and zero-damage benchmark above.
The current net supports a roughly constant H scale and depth-dependent
P scale over its measured range. Its B failed to transfer across splits.
Neither those coefficients nor the preferred families are universal.
Freeze forecasts before grading additional deep lanes. Keep timed testing
separate from this diagnostic.

### What reversed B on the achieved-depth panel, 22 December

Run OPENBLAS_NUM_THREADS=1 python component_b.py "$RUN" on either panel.
Replay of the portable conversion matched x, adj and fixed on all 9,996
eligible historical roots. No second net has been measured here.

Across the 36 anchor cells, 1,331 dev and 909 validation roots contribute
nonzero D. Cells repeat roots. Count and magnitude separate as follows,
excluding zero differences. Positive D means deterioration.

| Split | Losses | Gains | Mean loss | Mean gain | Sign imbalance | B |
|---|---:|---:|---:|---:|---:|---:|
| dev | 5380 | 4774 | 8.53 | 7.69 | .060 | .111 |
| val | 3733 | 3490 | 6.24 | 7.50 | .034 | −.059 |

With loss fraction p and conditional magnitudes l and g, B equals
(p l − (1−p) g)/(p l + (1−p) g). Sign imbalance 2p−1 assumes l=g.
Magnitude reverses the result. Across 4,000 phase-stratified whole-root
draws per split, dev minus val B is .170 [−.002,.329], sign imbalance
difference .026 [−.061,.111]. These are exploratory pointwise intervals.
At achieved candidate depth 10+ B is .151 vs −.175, about 30% of
absolute damage in each split. At 7–9 it is .058 vs −.018. These
are budget-selected depths, distinct from the fixed-depth 6M study.

The ten largest roots by summed absolute damage carry 9.2% vs 13.8%
of mass. Omitting them gives .108 vs .018. Omitting 50 gives .079
vs .061, removing 30% vs 42% of mass. This is a sensitivity check only.
Never discard such roots from main utility. Trimming uses observed ranks.

Using identical per-cap H,P and dev k,A, compare validation RMSE in pp.
Caps truncate signed differences symmetrically only when estimating B.

| B estimator | D anchors | D omitted | N anchors | N omitted |
|---|---:|---:|---:|---:|
| zero | .05150 | .02501 | .05953 | .03701 |
| raw | .08231 | .02573 | .06834 | .04335 |
| sign | .06543 | .02154 | .05971 | .03823 |
| cap 5 | .07241 | .02262 | .06263 | .04006 |
| cap 10 | .07724 | .02396 | .06523 | .04158 |
| cap 25 | .07594 | .02356 | .06449 | .04115 |

Keep the frozen forecasts unchanged. Sign is worth checking for D, with
no demonstrated improvement for N. Next distinguish repeated exposure to
the same rare move pair from genuinely independent severe outcomes before
fitting severity by depth. No inference of Elo or transfer to a new net.

### Repeated ordered pairs and severity, 22 December

Run OPENBLAS_NUM_THREADS=1 python component_pairs.py "$RUN" with panel.npz
and either the historical sibling deep records or the portable traces.
For each nonzero D at the 36 anchors use the D2 move at achieved D3
depth followed by the D3 move. Keep reversed pairs distinct. Group only
within one root. The observed weights answer the original budget-grid
question. Equal weights per pair are a sensitivity check. All intervals
are pointwise 95%, 4,000 phase-stratified whole-root draws per split,
paired across estimators. Repeated comparisons are dependent.

| Count each ordered pair | Dev n | Val n | Dev B | Val B |
|---|---:|---:|---:|---:|
| Every occurrence | 10154 | 7223 | .111 | −.059 |
| Once per margin | 2818 | 1943 | .092 | −.048 |
| Once per achieved depth | 2748 | 1970 | .051 | −.013 |
| Once overall | 2008 | 1391 | .090 | −.007 |

Dev minus val falls from .170 to .097 [−.040,.229]. The reduction
.073 [−.024,.162] is uncertain. Mean loss minus mean gain in expected
score points changes from .842 to .538 [−.659,1.736] on dev and
−1.267 to −.452 [−1.704,.726] on val. Symmetry remains plausible.

For an exploratory absolute change threshold of 25 expected-score
percentage points (distinct from 25 cp), 224 dev and 119 val unique
pairs account for 54% and 47% of absolute mass after deduplication.
Val has 61 distinct severe losses vs 58 gains but 260 loss exposures
vs 310 gains. Their signed contribution to overall val B changes
from −.047 to −.003 when counted once. Dev has 124 vs 100 distinct
severe outcomes, 619 vs 519 exposures, contribution .067 to .071.

Counting once within each achieved-depth band, dev/val B is .275/.067
through depth 6, .000/.023 at 7–9 and .132/−.081 at 10+. Deep split
gap falls from .326 [.052,.577] to .213 [−.006,.421]. Bands can share
pairs. These results do not justify trimming severe positions or fitting
a universal depth slope. Keep B=0 as the prediction benchmark and test
frequency and severity separately on fresh roots. No change to forecasts.

### Piece count, severe disagreements and the depth curve for B, 22 December

For the g4-1450-900-12 panel run the following in the analysis directory.
The second command performs bounded local searches if checkpoints are
missing. It uses one worker and resumes by verified lane or move.

```sh
RUN="$BUILD/fp-model-20261222"
OPENBLAS_NUM_THREADS=1 python component_special.py "$RUN" > "$RUN/special.log"
python -Bu special_replay.py "$RUN" > "$RUN/pilot.log"
```

All 36 anchor cells use the 1M restricted-move judge. Severe means an
absolute difference of at least 25 **expected-score percentage points**
between D2 and D3 moves at equal completed depth. Either sign counts.
On 9,996 eligible roots, 290 have a severe event. Root incidence by
piece count including pawns and kings is 53/3,329 (2–12), 56/1,871
(13–20), 181/4,796 (21–32). Mean D3 depths differ (10.10, 9.02, 8.55).
For each band reweight each exact achieved depth 7 through 11 to the
pooled exposure mix (16.7%,25.4%,26.4%,20.5%,11.0%). This diagnostic
uses both splits. Pointwise 95% intervals resample whole roots within
phase and split 4,000 times, holding the target mix fixed.

| Pieces | P | Severe per comparison | Severe given change | A in pp | B |
|---|---:|---:|---:|---:|---:|
| 2–12 | 8.13% | 0.273% | 3.36% | 2.16 [1.58,2.81] | .063 |
| 13–20 | 7.38% | 0.463% | 6.27% | 4.84 [3.92,5.87] | −.003 |
| 21–32 | 7.75% | 0.634% | 8.17% | 6.70 [6.13,7.30] | .020 |

High minus low severe rate per comparison is +.360 pp [.212,.510].
All three B intervals include zero. Piece count predicts severity in this
sample. Phase, score saturation in the WDL mapping, material imbalance
and selection into achieved depth remain possible explanations.
This comparison does not classify the differences as tactical errors.

Fit A by least squares on development anchor disagreements including
zero score differences, one observation per exposure. With n pieces,
A(n) = 4.4170 + .23867 (n − 16) pp. In validation average predictions
over the observed disagreements in each band and budget/margin cell.
Equal-cell conditional A RMSE drops from 2.630 to 1.419 on 108 anchor
cells and 3.070 to 1.872 on 90 omitted-margin cells versus constant 5.004.
This uses known disagreement locations. An advance forecast also needs
their distribution. The bands were explored on the same roots.

Fit B(h) = b exp(−k max(h−4,0)) at achieved D3 depth h by regressing
sign(D) weighted by |D| on dev anchors. Require b in [0,1] and scan k
from 0 to 2 by .001. The fit hits b=1, k=.573. For each cell average
|D| B(h) over dev exposures and compare with validation mean signed D.
RMSE in pp for zero / constant / exponential is .05150 / .08132 / .06698
on anchors and .02501 / .02734 / .02708 on omitted margins. Omitted
dev cells supply their severity and depth mix only. Keep zero as the
benchmark. These results do not establish true zero damage.

The 343 severe ordered pairs include 216 with both 6M Stockfish labels.
Of those, 213 retain direction and 177 remain severe. The available
subset comes from an earlier fixed-depth study. For each pair choose
its earliest severe depth and lowest margin there. In 259 cases the
saved D3 lane completed another iteration or more. At its final depth
170 have the same move as the extended D2 trace. Agreement can be on a
third move and need not imply correct play.

### Sensitivity to the utility scale

Repeat the depth standardization using raw 1M Stockfish cp from the
same mover perspective. Verify every disagreement against the utility
panel. Restrict cp comparisons to pairs of finite scores. The last column
counts cases with both scores above +200 or both below −200 cp among
finite gaps of at least 100 cp. All percentages weight exposures.

| Pieces | Finite coverage | Gap ≥50 cp | ≥100 cp | ≥200 cp | Both far ahead or behind |
|---|---:|---:|---:|---:|---:|
| 2–12 | 98.40% | 19.26% | 9.49% | 4.08% | 55.23% |
| 13–20 | 100% | 29.02% | 12.41% | 3.25% | 40.07% |
| 21–32 | 99.81% | 23.03% | 5.32% | 0.97% | 22.86% |

Among finite pairs with the better move within ±100 cp, gaps of 100 cp
or more occur in 3.84%, 3.81%, 2.94% respectively. This conditions on
the outcome. The raw cp check and the nonlinear expected-score mapping
measure different effects. Avoid inferring fewer tactics in sparse
positions or changing pruning from piece count alone. Next check a
pre-search estimate of how balanced the position is for predicting A.

### Four high-impact replays

Among the 216 pairs with 6M coverage, within each sign and piece group
(≤16, >16) select the maximum original |D| times exposure count.
This selection deliberately emphasizes unusual cases. Replay the earliest
affected margin and the control using the frozen probe, full history,
target 16 and cap 24M nodes per lane. Verify the common trace prefix.
Judge both original moves and any additional last completed choices with
Stockfish 16, 12M nodes per restricted move, one thread and 64 MiB.
The last exact PV can report fewer nodes (9.74M for b4a6). Use completed
Chilo iterations at common depths. Scores are from the mover's perspective.

| Root | D3 margin | Initial depth | D2 / D3 moves | SF cp at 12M | D at 1M / 6M / 12M in pp | Last depths D2 / D3 | Agreement through last common depth |
|---|---:|---:|---|---|---|---|---|
| endgame-1048 | 0 | 12 | g8e6 / g8c4 | +724 / +29 | +48.35 / +48.55 / +48.55 | 16 / 16 | g8e6 at 16 |
| opening-2506 | 0 | 8 | b4a6 / d8a5 | −33 / −214 | +48.50 / +48.35 / +48.05 | 14 / 14 | b4a6 from 9 |
| endgame-1744 | 174 | 9 | g6g7 / d1d6 | +18 / +274 | −49.50 / −49.35 / −49.45 | 14 / 14 | d1d4 from 13 |
| opening-2206 | 0 | 8 | e6c4 / e6d7 | −136 / −99 | −39.60 / −23.80 / −17.55 | 14 / 15 | e6d7 from 10 |

The seven-piece endgame-1048 still disagrees at 15. All four original
directions survive the deeper judge, but opening-2206 falls below the
severity threshold. In endgame-1744 D3 chooses d1d4 at 10 and D2 at 13.
Stockfish scores that third move +268 cp at 12M. With only four selected
cases the observed convergence is illustrative. Preserve the exposure
weights and both signs in the main analysis. No change to frozen forecasts.

### Root evaluation and conditional severity, 22 December

The historical grid contains root decisions, without the static evaluation
at each internal pruning site. Test the pre-search root NNUE score E and,
separately, the same lane's completed depth-3 score R. All disagreements
in this panel occur at achieved depths h ≥4. R is available after the
third iteration and can already reflect pruning. One root had differing
depth-3 scores across lanes. Treat h as a retrospective covariate.

For the historical panel, from this directory with absolute BUILD and RUN
as above, link the original objects and use the explicit runtime weights.

```sh
p="$BUILD/fp1-250-sprt-20261219"
g++ -static -std=c++17 -O3 -DNDEBUG -DCHILO_AVX2 -mavx2 $(cat "$p/flags1.txt") \
  "$BUILD/g4-1450-900-12/source/eval_fen.cpp" "$p"/obj1/release-avx2/*.o -o "$RUN/eval_fen"
OPENBLAS_NUM_THREADS=1 python -Werror::RuntimeWarning component_eval.py "$RUN" > "$RUN/eval.log"
```

The script pins the historical executable, objects, net and root order.
Ordered score SHA256 (default JSON list serialization)
`a0b6366aa0cc9145c96065e55e65c63c4f36a2693271e4c0904193f7c94f4e77`.
For a new net include fen and root_eval in each verified portable trace
row before hashing. Compute root_eval from the reconstructed FEN with the
matching evaluator and explicit net, mover perspective in engine units.
Pin the evaluator hash in the profile. Record the score distribution.
The 100 and 300 scales are exploratory choices for this net.

Fit absolute expected-score differences on dev anchor disagreements by
least squares including ties. Use intercept, n−16 pieces, optionally h−9,
and a balance feature q(s)=1/(1+(s/300)^2). Also tested log(1+|E|/100).
Clip A to [0,100]. Compare validation RMSE in expected-score pp per
disagreement and on means within the earlier piece bands × budget ×
margin. Validation includes 11,772 anchor exposures on 1,386 roots and
5,989 omitted-margin exposures on 731 roots. Both use observed changes.

| Predictors | Event anchors | Event omitted | Group anchors | Group omitted |
|---|---:|---:|---:|---:|
| n | 9.1692 | 9.1073 | 1.4187 | 1.8718 |
| n, q(E) | 9.1651 | 9.1058 | 1.4058 | 1.8389 |
| n, q(R) | 9.1456 | 9.0768 | 1.4045 | 1.8327 |
| n, h | 9.1780 | 9.1718 | 1.5578 | 2.1554 |
| n, h, q(E) | 9.1736 | 9.1721 | 1.5491 | 2.1305 |
| n, h, q(R) | 9.1528 | 9.1429 | 1.5537 | 2.1346 |

Relative to n alone, q(E) changes event RMSE by −.0041 [−.0212,.0155]
and −.0016 [−.0309,.0326]. The exploratory fit
A = 3.06284 + .20956(n−16) + 1.93878 q(R) changes it by
−.0236 [−.0436,−.0029] and −.0306 [−.0609,.0005]. Intervals use
4,000 paired phase-stratified validation root resamples, fixed fits,
pointwise 95%. Validation was previously inspected. The log feature
also fails to establish an incremental benefit for E.

For each feature set separately regress sign(D) weighted by |D| to
estimate B, clipped to [−1,1]. Average predicted A B on observed
disagreements over all validation roots per cell, using zero elsewhere.
No fitted signed model beats D=0 (.05150/.02501 anchor/omitted RMSE).
The n,q(R) model gives .08568/.02861. Retain the piece-only A and zero
signed benchmark for now. No policy change or forecast revision follows.

### Internal D3 evaluation intervention, launched 22 December 2026

Frozen run in the main checkout build/fp-site-b-20261222. Contract SHA256
`0d0277eb63a0d2cb29cd2ae631d7ae0bf112f1fe00dc2da2098d33ff2a034d77`.
The operator requested six local workers for about 3–4 hours. Pilot 36
roots in 32.9 seconds, reused at launch. User service started 16:32:25 CET.
Stop dispatch at 20:12:25 then drain up to six pending roots. A time
boundary can leave either stage incomplete. No match or engine adoption.

The question is whether signed damage depends on the internal static
score at an actual pruning decision. Compare all four combinations at
equal completed depth for each root, holding D1=250 D2=300 fixed.

- off is the saved extended D2 move at the target depth.
- all replays the original D3 margin zero. Require exact trace parity
  including scores and cumulative nodes at every completed iteration.
- near permits D3 cuts only at |staticEval| < 300 Chilo units.
- far permits D3 cuts only at |staticEval| ≥ 300.

All ordinary eligibility conditions and D1/D2 behavior remain intact.
Threshold 300 is exploratory, specific to this net. Use the same
9,996 roots as the previous panel (indices 2970,3506,9024,9422 excluded).
Python shuffle seed 20261222. The targets are the depths reached by
original D3 zero at 320k and 1.28M nodes. A single cold trace per lane
covers both. Depths can coincide. Max 8M nodes per search. Mark any
short trace, report coverage, and pair only available equal depths.
No partial decisions. The target selection itself depends on all-cuts
search. These are policy interventions with different resulting trees,
not individually causal labels for cuts.

Each zlib JSON records/IIII.z holds three lanes in all, near, far order.
The key binds contract bytes and original queue line without newline.
Verify checksum on canonical JSON excluding checksum. Add scores to the
queue's existing Stockfish 16 restricted 1M per-move labels. Equal moves
need no label. Stage 2, if time permits, independently grades original
and novel disagreements at 6M per move in deep/IIII.z, keyed to the
verified primary record excluding checksum. Compare only paired support
and check overlap with earlier 6M grades. Report the two stages separately.

For each counts entry [key,count], site_run.decode returns iteration,
ply, negative static score flag, absolute score bin (cuts at 100,200,
300,450,600), alpha minus static score bin (50,100,200,400), pieces
bin (13,21), move index >3, in check, cut performed. Bins include their
lower edge. Count one opportunity per otherwise prunable D3 quiet move,
including gate refusals. Quiet moves preserve piece count. The sum of
actual cuts must equal the engine counter. Restrict analysis to iterations
through the target, dropping any incomplete iteration. Separate the last
iteration from prior ones. Histograms are aggregated within the root.

For analysis use the existing sf16 mover utility. Primary target is the
1.28M achieved depth. Compare Dnear and Dfar against off, plus paired
incremental damage Dall−Dfar and Dall−Dnear. Report interaction
Dall−Dnear−Dfar, absolute severity, B and exposure/node costs separately.
Use whole-root paired intervals stratified by phase and split. Compare
against zero and existing piece-count benchmarks on validation. Do not
fit predictive features on post-treatment outcomes. A time-limited run
should report its completed shuffled prefix and any out-of-order tail.

To monitor or request a pause use the frozen directory. Resume only
after the process exits, clearing STOP if set. The file lock prevents
duplicate runners. Use an explicitly authorized new duration on resume.

```sh
cd /home/nicu/Sources/chilo/build/fp-site-b-20261222
tail -f progress.log
# touch STOP
# After exit and clearing STOP, from this directory
systemd-run --user --unit=chilo-fp-site-b-20261222 --collect \
  --working-directory="$PWD" --property=Nice=5 \
  --property=StandardOutput=append:"$PWD/progress.log" \
  --property=StandardError=append:"$PWD/progress.log" \
  --setenv=OPENBLAS_NUM_THREADS=1 --setenv=OMP_NUM_THREADS=1 \
  /home/nicu/Sources/chilo/.venv/bin/python -Bu site_run.py --seconds 13200
```

For fresh preparation only, create a sibling build directory with records/
and deep/. Run site_build.py and site_prepare.py with its absolute path.
Copy site_run.py and pipeline.py there. Freeze contract.json via pipeline.encode
on a dict containing runtime [sys.version,chess.__version__] and files
mapping each of site_run.py, pipeline.py, engine.py, probe, site_search.cpp,
weights.bin, stockfish-16 and queue.jsonl to SHA256. These preparation
scripts pin the historical package and source. Never regenerate over a run.

### Internal evaluation intervention results, 22 December 2026

Run OPENBLAS_NUM_THREADS=1 python site_report.py "$BUILD/fp-site-b-20261222"
from this directory. This offline reader checks the frozen contract, file
hashes, primary and secondary record keys and checksums, replay traces and
gate histograms. It regenerates site-panel.npz. No search is launched.

Stage 1 finished all 9,996 roots at 18:45. Stage 2 paused at 20:12 after
the first 2,898 shuffled roots, 1,835 restricted move scores. 1,076
overlap with the earlier 6M study. All agree in cp, mate, depth and nodes.
The original queue and records remain available for resume.

Report complete matched lanes only. The 8M cap excludes 17 roots at the
1.28M-derived target (4 in stage 2) and 2 at the 320k-derived target.
Node savings are ratios of total completed nodes vs D2 on those roots.
The mean achieved depths are 10.99 and 9.07 respectively. D is mean
signed deterioration in mover expected-score percentage points vs D2.
Positive means worse. B is summed D divided by summed absolute D.
Intervals are pointwise 95%, resampling whole roots 4,000 times within
phase and split. The target is common depth per root, not equal nodes.

| Target / gate | Changed | A | D | B | Nodes saved |
|---|---:|---:|---:|---:|---:|
| 1.28M all | 14.98% | 4.24 | .006 | .009 | 23.42% |
| 1.28M near | 12.65% | 4.99 | .023 | .037 | 7.47% |
| 1.28M far | 11.25% | 4.29 | .002 | .005 | 12.97% |
| 320k all | 12.98% | 4.99 | .044 | .068 | 19.04% |
| 320k near | 10.40% | 5.13 | −.012 | −.023 | 6.22% |
| 320k far | 8.39% | 4.59 | .037 | .095 | 9.81% |

At the primary target 74.61M of 245.92M final-iteration all-policy D3
cuts are near (30.3%), against 79.69M of 234.79M previously (33.9%).
The gates change subsequent opportunities. Adding near to far saves
10.45% of D2 nodes with D change +.003 [−.075,.082]. Adding far to
near saves 15.95% with change −.018 [−.092,.054]. Damage interaction
is −.020 [−.126,.082]. Near minus far D is +.021 [−.054,.099],
and B difference +.032 [−.104,.175]. At 320k D difference is −.049
[−.134,.035]. No reliable signed ranking from the full 1M judge.

#### Deeper judge and selection

| Same 2,894 primary roots | D 1M | D 6M | Paired D change | B 1M → 6M |
|---|---:|---:|---:|---:|
| All | .047 | .161 | .114 [.038,.193] | .069 → .247 |
| Near | .102 | .202 | .100 [.037,.172] | .171 → .353 |
| Far | −.031 | .022 | .053 [−.004,.117] | −.075 → .053 |

Near minus far at 6M is +.180 [.041,.329], but +.133 was already
present on the same roots at 1M. The paired change in the contrast
is +.047 [−.017,.115]. At 1M the remaining roots give −.025.
At 6M the dev contrast is +.326 and validation −.038. Removing the
ten largest absolute contrasts across the sample gives +.075.
At 320k the 6M contrast is −.069 [−.230,.085].

As an exploratory adjustment for the unusual prefix, estimate the 6M
mean by the full 1M mean plus the paired 6M minus 1M mean on the prefix.
Apply separately to signed and absolute mass before dividing. Resample
prefix and remainder separately with fixed weights. This assumes random
prefix inclusion and gives estimated D of .120 [.018,.225] all, .123
[.020,.227] near and .055 [−.030,.142] far. The estimated contrast
+.068 [−.031,.168] remains uncertain. These are estimates, not complete
6M measurements. Reserve the remaining 7,085 eligible primary roots for
checking the deeper-judge shift and near minus far contrast separately.

#### Modelling B with the observed internal evaluations

On development roots regress sign(D) weighted by |D| for all cuts, clip
to [−1,1]. Estimate magnitude by the piece-count linear fit on development
disagreements, conditional on observed move change. Compare validation
per-root D RMSE. The internal features are fractions of cuts near equality
in the final and earlier iterations separately (zero for no cuts). These
are post-search diagnostics. They cannot select a policy before search.

| B predictors | Primary | 320k |
|---|---:|---:|
| Zero | 3.9832 | 4.2320 |
| Constant | 3.9927 | 4.2323 |
| Piece count and depth | 4.0112 | 4.2191 |
| Plus internal fractions | 4.0296 | 4.2337 |

Both conditional D and absolute-mass-weighted sign RMSE worsen when adding
internal fractions. Do not adopt a gate. The deeper judge shift deserves
confirmation before fitting more curves. Keep the 6M sample boundary at
queue offset 2898 when analyzing a subsequent continuation.

### Sampling variation in B, 22 December

Run OPENBLAS_NUM_THREADS=1 python site_sampling.py "$BUILD/fp-site-b-20261222" "$BUILD/fp-model-20261222"
using the two verified panels. Restrict 6M to the original 2,898 shuffled
IDs including four short traces, even after the second stage continues.
Check the two panels agree exactly on all shared zero-margin D values.

For a fixed policy, budget, judge and root population let Y be the signed
utility loss on one root. The population target is E[Y]/E[|Y|] when
the denominator is positive. Its sample estimate is a random ratio of
sums. Accounting for covariance matters when estimating damage from
components. Resample whole roots, and recompute the ratio and the mean
loss together. A root-level sign alone gives equal weight to small and
large changes and estimates a different quantity. No per-root randomness
in a deterministic engine is required to explain sampling variability.

For D3 zero at the 1.28M-derived depth, 1M judge, 923/9,979 roots give
nonzero Y. Just 81 have |Y| ≥25 pp. They supply 46.7% of absolute mass
and 74.2% of summed squared ratio influence (Y − B |Y|)². The largest
1% by magnitude supply 53.7% of mass. No single deletion moves B by
more than .0081. The concentration index (sum |Y|)² / sum Y² is 263
equal-weight contributions, a descriptive quantity. On 6M prefix data
242/2,894 are nonzero and 28 severe, supplying 58.6% of absolute mass.
The index is 66. These bounded losses have concentrated tails. The
large-sample ratio is approximately bell shaped in the bootstrap.

Phase and split stratified bootstrap, 10,000 draws per size, preserving
stratum shares by largest remainder. Percentile ranges below illustrate
sampling variation under the empirical 1M distribution. Exclude one
undefined zero-mass draw at size 100. Sizes beyond 9,979 are projections.

| Roots | SD of B | Central 95% |
|---:|---:|---:|
|100|.577|−.970 to .973|
|400|.306|−.586 to .614|
|2,000|.138|−.258 to .282|
|5,000|.087|−.160 to .182|
|9,979|.062|−.110 to .132|
|20,000|.044|−.076 to .096|
|30,000|.036|−.061 to .078|

At 9,979, 43.9% of draws are negative. This is a bootstrap frequency,
not a posterior probability. SD scales approximately as 6.2/sqrt(N)
above 2,000 on this population. The 6M prefix SD is .117 at 2,894.
On identical roots B rises from .069 to .247, paired change +.178
[.065,.297]. Sign-only imbalance at 6M is .132 [.008,.256].
The new 6M sample remains reserved to check generalization.

Paired comparisons use 4,000 draws and pointwise 95% intervals.
At the primary target B below depth 10 minus B at 10+ is .036
[−.218,.310] for 1M and −.300 [−.791,.212] on the 6M prefix.
Achieved depth also selects different roots. On all 9,996 earlier
1M roots, the paired zero-margin change from 320k to 1.28M is −.058
[−.235,.114]. At 1.28M, 174 minus zero is .128 [−.012,.268] and
750 minus zero .038 [−.141,.214]. No stable dependence established.
Keep the frozen cloud forecasts and defer the next experiment decision.

### Completed local 6M confirmation, 23 December 2026

Both stages finished at 00:24:58 CET. Run OPENBLAS_NUM_THREADS=1
python site_confirm.py "$BUILD/fp-site-b-20261222" from this directory.
It verifies the records and saves complete-panel.npz separately from the
interim site-panel.npz. The completed site_report.py path now calls the
same confirmation. All 9,996 primary and secondary checkpoints passed.
All 3,904 overlapping labels among 6,588 6M scores matched the earlier
study in score, mate, depth and reported nodes.

Preserve the first 2,898 shuffled IDs as the exploratory subset. Analyze
the remaining 7,098 first. The matched primary depth target excludes
17 short traces, four initial and 13 reserved. Chilo depth is held equal
within each root. Intervals use 4,000 paired whole-root draws stratified
by phase and split, pointwise 95%. D3 zero versus disabled follows.

| Primary sample | Roots | B 1M | B 6M | Paired change |
|---|---:|---:|---:|---:|
| Reserved | 7085 | −.017 | −.031 | −.014 [−.079,.052] |
| Initial | 2894 | .069 | .247 | .178 [.063,.295] |
| Pooled | 9979 | .009 | .054 | .044 [−.013,.103] |

The large judge effect did not replicate. The measured pooled B supersedes
the interim adjusted .195 estimate. At 6M B is .054 [−.074,.179] and
signed loss .033 [−.046,.114] expected-score pp. Pooled B at the 320k
target is .052 [−.089,.193]. The paired high minus low B on common
roots is .001 [−.179,.180]. This leaves room for small depth effects.

At the primary target 6M near minus far signed damage is −.039
[−.132,.058] on the reserved roots and .025 [−.056,.104] pooled.
Pooled near/far B is .095/.068. Their individual 1M to 6M changes
are marginally positive in the pooled sample but neither was confirmed
on the reserved roots. No support for selecting an evaluation gate.

Of 9,979 roots, 871 give nonzero 6M loss or gain. The 83 with absolute
changes ≥25 pp account for 50.7% of absolute mass and 77.5% of summed
squared ratio influence. Bootstrap SD .065 is close to .062 at 1M.
Removing ten largest absolute judge shifts reduces the pooled D shift
from .027 to .012 pp. Retain all for the main estimate.

Primary 6M B is .136 dev and −.077 validation. Using the prior model
comparison with 6M labels, conditional validation D RMSE is 3.901 for
zero, 3.915 constant, 3.949 pieces plus depth and 3.968 adding internal
fractions. At the 320k target the errors are 4.159, 4.163, 4.164 and
4.170. Keep zero as a predictive benchmark. No zero-damage conclusion,
engine setting change or revision of the frozen cloud forecasts.

### Independent overnight confirmation launched 23 December

Local directory build/fp-independent-20261223 in the main checkout.
Frozen contract 4db64327a062d66c48c2c60be9422563c69e77ee5616c22daaa2edd65082e569.
The four-worker user service chilo-fp-independent-20261223 started
00:42:36 CET with a fixed dispatch deadline of 09:42:36. Finish in-flight
roots after the deadline. Queue length is a ceiling. No new cloud data,
evaluation-model refits or selection on new outcomes at preparation.

The original self-play sources supplied 3,115 unused starts after
exclusions. independent_pool.py produced 3,105 balanced primary roots.
Preserve roots.jsonl and provenance.json under initial/ before running
independent_extend.py (Python 3.14). It supplements those histories with
archived Chilo PGNs from net-g4t4-vs-g4t1-spsa150b and
nmpboot-vs-nmpctl-g4t4. Source mixture differs from the earlier 10k.
Block prior study start and root EPDs, prior pilot groups and timed D3
book starts. Keep distinct root EPDs, source games and full histories.
Original phase rules apply. Both cohorts use shuffled phase triplets.

- First 7,722 roots are primary. One per unused opening, 2,574 per phase.
  Report this cohort alone first, including breakdown by source.
- Next 12,276 roots are supplemental, different games and at most one
  position per opening per phase. Across the queue there are 7,723
  normalized starts. Use the group key to resample entire openings for
  any expanded analysis. Do not count these as 19,998 independent roots.
  Do not learn on one phase and validate on related games in another.
- A deadline may leave a partial cohort. Report missing records, any
  noncontiguous tail and coverage. Keep the primary results separate.

Frozen 10k probe, g4-1450-900-12, D1=250 D2=300, D3 off and zero,
D4+ disabled. Each root gets four direct cold searches at 320k and
1.28M. Extend D2 to the candidate depth if needed (100M ceiling).
Score each distinct move required for equal-depth, equal-budget completed
and actual comparisons once with Stockfish 16, restricted 1M nodes,
one thread and 64 MiB. Keep provisional decisions distinct from completed
iterations. Check prefixes and flag depth ceilings and short references.
Primary comparison is signed D and B at the depth achieved by zero at
1.28M. Secondary measures include 320k, H, G, P, A, actual utility,
rare-event concentration and transfer of the earlier models as frozen.
Use the same sf16 mover utility, phase-stratified whole-root intervals
for the primary cohort and retain both signs. The separate timing pilot
replayed 24 old roots in 41.6 seconds. All 96 traces, decisions, nodes,
lower-bound flags and cut counts matched. Pilot records are under smoke/.

Monitor with tail -f progress.log. The systemd user service survives
logout and uses Restart=on-failure with a 30 second delay. The deadline
is an absolute Unix timestamp in deadline, unchanged by a restart.
The runner checks file hashes and runtime, takes an exclusive lock,
fsyncs then atomically replaces per-root JSON files, and checks prior
keys and checksums on restart. Failed roots get three attempts, then a
second pass if time remains. Review unresolved counts at closeout.
Touch STOP for a graceful pause. After exit clear STOP before resuming.
Only launch if authorized. From the frozen directory, to resume within
the same time allowance use

```sh
systemd-run --user --unit=chilo-fp-independent-20261223 --collect \
  --working-directory="$PWD" --property=Nice=5 --property=Restart=on-failure \
  --property=RestartSec=30s --property=StandardOutput=append:"$PWD/progress.log" \
  --property=StandardError=append:"$PWD/progress.log" \
  --setenv=OPENBLAS_NUM_THREADS=1 --setenv=OMP_NUM_THREADS=1 \
  /home/nicu/Sources/chilo/.venv/bin/python -Bu independent_run.py "$(cat deadline)"
```

### Independent overnight confirmation results, 23 December

Completed 08:27:04 CET in 7h44m28s, 75.5 minutes before the dispatch
deadline. The frozen runner's remaining minutes measured budget slack.
Future versions explicitly label the budget and omit it at completion.
From analysis run python independent_report.py "$BUILD/fp-independent-20261223".
All 19,998 record hashes, keys, identities, openings and exclusions
verified. 12,591 Stockfish 1M labels, zero unresolved or ceiling cases.
D2 extensions were short at five 1.28M and one 320k comparisons. Preserve
direct comparisons for all roots. Use available reference support per
depth. All intervals below are paired pointwise 95%, 4,000 draws.
Stratify primary roots by phase. For supplemental and expanded estimates
resample entire opening groups. In the contrast keep both cohorts of
each group together. Utility units are sf16 expected-score pp.

| Population | 320k B | 1.28M B | 1.28M signed loss D |
|---|---:|---:|---:|
| Primary 7,722 | .121 [−.032,.270] | .030 [−.108,.167] | .021 [−.076,.118] |
| Supplement 12,276 | .099 [−.019,.214] | .211 [.103,.315] | .151 [.072,.230] |
| Expanded 19,998 | .108 [.017,.199] | .142 [.055,.226] | .101 [.038,.163] |

At 1.28M the primary 7,720 usable roots give B .033 from the JSONL
archive and .029 from the PGN archive. Supplemental B is .211 and .212
in the two PGN archives. The supplemental minus primary gap .181
[.002,.350] is exploratory. The severe component (absolute difference
≥25 pp) contributes .193 to supplemental B vs .044 to primary B.
It includes 83 deteriorations and 44 improvements vs 37 and 32. The
gap is not confined to one phase or archive. Sampling and phase selection
differ between cohorts. Retain the primary result separately. The expanded
estimate weights games across 7,723 opening groups. Its paired B change
from 320k to 1.28M is .034 [−.082,.149]. No reliable depth trend.

Primary transfer uses the prior zero-margin trend evaluated at the mean
control depth, piece-only A averaged over observed disagreements and
G = .460983 H. No refit. Only one margin was tested.

| Target | H predicted / measured | P predicted / measured | A predicted / measured | G predicted / measured |
|---|---:|---:|---:|---:|
| 320k | .203 / .202 | .122 / .132 | 4.90 / 4.98 | .093 / .076 |
| 1.28M | .241 / .232 | .152 / .153 | 5.08 / 4.57 | .111 / .085 |

At 1.28M, 69 primary roots contributed 50.4% of absolute damage.
Bootstrap SD .069 agrees with the prior approximate .071. Actual D3
gain including partial decisions was +.030 [−.067,.129] primary and
−.011 [−.076,.052] expanded. No policy change. Keep the cloud
margin forecasts frozen.

## Deep D3 grid return, 2026-12-23

Archived ~/Tune/futility/cloud-10k/chilo-fp-deep-grid-20261222-results.tgz
SHA256 08c4578495ad243ceeccde22c6e9e31fee01ef8116d7acd3f74e34335171e018.
All 50,000 new searches on the same 10,000 roots passed the 320k
prefix and identity checks. Two roots reached the depth ceiling in the
combined lanes. No new exact cap ties. Frozen forecasts above predate
the return. No model parameters changed.

Use the main checkout's build/fp-deep-grid-20261223 as G with the
archive and previous sibling runs intact. From this analysis directory
use the project venv with OPENBLAS_NUM_THREADS=1 and OMP_NUM_THREADS=1.
grid_return.py "$G" regenerates the verified queue. The original
contract lists the eight frozen runner modules and their hashes.
Resume only the unchanged run with python -Bu "$G/runner/grid_finish.py" "$G"
after checking the user unit chilo-fp-deep-grid-20261223 is inactive.
Four workers, per-root checksums, STOP file between roots. Stage 1
added 298 missing Stockfish 16 labels at 1M nodes per move. Stage 2
extends 881 D2 references with a 100M cap and grades missing moves.
python -B grid_check.py "$G" 1 reports direct comparisons. Use 2 after
Complete for attribution. Stage 1 disagreement excludes pending controls.

Actual decisions including partial iterations, expected-score percentage
points, 4,000 paired whole-root bootstrap samples within phase and split.
Positive favors 50 over zero. Intervals are pointwise 95%.

| roots | 320k | 1.28M | change |
|---|---:|---:|---:|
| development | −.0152 | −.0366 | −.0214 [−.1508, .1103] |
| validation | +.1258 | −.0835 | −.2092 [−.3788, −.0438] |
| pooled | +.0412 | −.0553 | −.0965 [−.1983, .0099] |

The validation reversal starts from a much stronger shallow result than
the development baseline used in the forecasts. Neither forecast of a
positive change replicated in sign. The pooled interval includes zero.
At 1.28M the gains over D2 in order 0/50/100/174/300/450/600/750
were +.0792/+.0239/+.0316/−.0062/+.0077/+.0026/+.0412/+.0187.
Every interval against D2 includes zero. Zero leads on point estimate.
Validation RMSE on five new margins was .07828 for VH−PAB, .04835
for kH−PAB, .04918 for kH and .05164 for predicting zero. This small
difference between kH variants gives little evidence for modelling B.

On 3,999 non-ceiling validation roots H at 50/100/300/450/600 was
.20355/.19505/.14204/.11878/.10703 plies. Deep anchor refitting
reduced RMSE from .02255 to .01601 (paired difference −.00653
[−.00684, −.00217]). The depth trend gave .02025. All comparisons
reuse the root population and do not establish timed strength.

Stage 2 completed with 72 additional labels. Six references were short
at 100M. Excluding them and the two ceilings leaves 9,992 common roots.
Validation P on 3,998 was .12956/.11781/.09930/.09455/.08404.
RMSE fell from .02879 for amplitude transfer to .00977 after refitting,
.00913 with fixed square root and .00575 with the continuous depth
trend (difference vs transfer −.02304 [−.02321, −.01734]).
Bootstrap intervals condition on fixed forecasts.

At 1.28M, same margin order as the eight pooled gains above, B =
sum(D)/sum(abs(D)) was .009/.114/.113/.137/.120/.118/−.002/.047.
All individual intervals and differences from zero-margin B include
zero. Exploratory mean B at 600/750 minus mean at 0/50/100 was
−.056 [−.186, .074]. At 750 dev +.243 and validation −.244 disagree.
At 50 vs zero G rose .09118 to .09915 but D rose .00586 to .06586,
so completed net fell .08532 to .03329. This is a sample decomposition.
Validation completed net RMSE was .09112 (VH−PAB), .05738 (kH−PAB),
.04263 (kH) and .06300 (zero). Retain B uncertainty and use zero
as a prediction baseline. No reliable margin curve for B yet.

## Sampling noise in deep-grid B, 2026-12-23

Run python -B grid_noise.py "$G" on the completed grid above. Use
9,992 common roots, 48 cells per root, distinct starting FENs. Pool
signed loss divided by pooled absolute loss, weighting cells by absolute
loss mass. Resample whole roots within phase and split 4,000 times.
The pooled estimate .0374 [−.0497,.1197] has SE .0426. Both zero and
modest positive constant bias are plausible for this population.

For each family test equal B by the maximum absolute pairwise difference
divided by its paired bootstrap SE. Center all differences jointly for
the approximate null distribution. Exploratory p values adjust within
each family only. All 48 cells .231, margins aggregated across caps .113,
caps aggregated across margins .644, margins at 1.28M .604, phases .536,
achieved D2 depth (≤9, 10, ≥11) .598. Depth groups vary by position
and cap, so their contrast cannot isolate causality. At 1.28M the
observed range .140 compares with a centered common-B bootstrap
5th/median/95th percentile of .082/.150/.238. No margin curve justified.

Approximate total independent roots for a single planned two-sided
5% test with 80% power, n times (2.802 SE / effect)^2, same mix,
label quality and covariance. For effects .10 / .05 respectively,
pooled B 14k / 57k, 1.28M zero B 30k / 119k, 1.28M paired 50 vs zero
33k / 134k, paired last vs first cap 38k / 153k. Estimates are planning
scales, without selection correction or protection against cohort shifts.

Post hoc split check using independent bootstrap streams gives dev
+.1103 vs validation −.0753, gap .1856 [.0155,.3575]. Cells with
|D| ≥25 expected-score pp on 170 dev and 105 validation roots contribute
+.0705 and −.0569 to the respective estimates (full denominators).
This explains about 69% of the observed gap arithmetically. It does
not establish a split effect after exploratory comparisons. Audit cohort
composition and tail labels before designing a larger grid. The separate
19,998-root study above has different coverage and is not pooled here.
