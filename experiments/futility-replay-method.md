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
