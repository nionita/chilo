# Modelling futility margins in a chess engine

**A measurement and fitting guide for Barbarossa and other engines with handcrafted evaluation**

Chilo research snapshot, 23 December 2026 · Forward futility pruning of quiet moves

## Contents

1. [What is being optimized?](#section-1)
2. [Identify the components with three moves](#section-2)
3. [Why damage is a signed quantity](#section-3)
4. [How we measured the quantities](#section-4)
5. [Candidate models and how to fit them](#section-5)
6. [Which formulas have empirical support?](#section-6)
7. [Local pruning risk, distance from root and the horizon](#section-7)
8. [Sampling noise and rare tactical positions](#section-8)
9. [A practical experiment for Barbarossa](#section-9)
10. [Implementation checklist and pseudocode](#section-10)
11. [From an offline model to playing strength](#section-11)
12. [Reproduction map](#section-12)

## Reading guide

- **Sections 1–3** define the objective, the experiment and the accounting identities.
- **Sections 4–6** explain the candidate formulas, fitting procedure and evidence.
- **Sections 7–8** cover earlier risk models, horizon effects and uncertainty.
- **Sections 9–11** give a Barbarossa experiment, implementation checks and match protocol.
- **Section 12** identifies the original evidence and scripts. This file is self-contained.

**Recommendation for Barbarossa.** Keep the current geometric progression as the incumbent. First ask whether its *scale* is right. Then let the ratio vary. Finally give individual depths freedom and test whether the extra parameters improve predictions on new openings. Start with the engine's existing pruning guards and score units. Chilo's numerical margins and fitted coefficients are examples specific to one engine, evaluator and search configuration.

**Central finding.** Extra completed depth and the probability of changing a root move are fairly predictable in Chilo. The balance between improvements and deteriorations is much harder to estimate. A model that buys too much nominal depth can lose badly. Use model predictions to select a small number of candidates, then measure their strength directly.

<a id="section-1"></a>

## 1. What is being optimized?

At a candidate site let

| Symbol | Meaning |
|---|---|
| r | Remaining depth at the pruning decision, in plies |
| p | Actual distance from the root, in plies |
| t | Nominal depth of the current iterative-deepening iteration |
| E | Static evaluation from the side to move, in engine units |
| α | Current lower search bound, in the same units |
| x | Gap α − E |
| mᵣ | Margin at remaining depth r |
| C | Search budget of the engine under test, usually nodes per root search |
| J | Independent judging budget, nodes per forced root move |

The Chilo gate is equivalent to

```text
if eligible(move, node) and x >= m[r]:
    undo tentative move
    continue to the next move
```

A larger margin skips fewer moves at a fixed site. Zero is aggressive. Infinity means disabled. Implement infinity with an explicit switch or depth mask to avoid integer overflow. A skipped move receives no artificial score. The node can still return a bound or score through the ordinary search of other moves.

In the frozen Chilo search the node is non-PV, the first ordered move is protected, and the move must be quiet, non-castling and non-checking. The actual gate can prune evasions. Some diagnostic samplers excluded positions in check. Keep these populations distinct. In Barbarossa inspect the actual predicate, including any move-specific gain, score correction, check, mate or passed-pawn exceptions. If the test is E + gain(move) + mᵣ ≤ α, log x = α − E − gain(move). Preserve any strict inequality. Do not silently change the algorithm to match this example.

With no extensions or reductions one expects p + r = t. In a selective search this often fails. Record all three. Remaining depth controls how much work is skipped. Distance affects how often a local error can matter at the root. The completed root depth is a third quantity.

For a tuple **m**, optimize expected move quality under the actual resource constraint. A useful offline objective relative to a fixed control is

```text
F(m) = Σ_C w(C) E_roots[U(actual candidate move) − U(actual control move)]
```

Choose the root population and nonnegative budget weights summing to one before fitting. Equal weights describe a diagnostic grid. For a particular time control, estimate the distribution of budgets, phases and depths from independent games. Report by budget as well as pooled. Nodes isolate search behaviour. Timed games also include evaluation cost, time management and hardware effects.

The original question about an acceptable risk at the root remains useful. One can maximize F subject to a bound on the frequency of serious losses at matched depth. The risk limit is a design choice. It cannot be deduced from the fraction of pruned moves.

<a id="section-2"></a>

## 2. Identify the components with three moves

To study level r, freeze the selected margins below r. Control R disables r and higher levels. Candidate M enables r at margin m and leaves higher levels disabled. In the D3 study R had D1=250 and D2=300. Compare full tuples the same way using an explicitly named control.

On the same position, history and cap C, run independent cold iterative-deepening searches. Save each completed iteration. Define

| Symbol | Definition |
|---|---|
| d, a | Last completed depth and move of R at C |
| h, z | Last completed depth and move of M at C |
| v | Move of R at exactly depth h |
| a′, z′ | Moves actually returned at C, including any use of an interrupted iteration |
| U(move) | Independent estimate of expected score for the root side, on a 0–100 scale |

**The key measurement is v.** If h exceeds d, extend the control search until depth h completes, preserving the original iteration sequence. If h is smaller, read the earlier iteration. The extra computation is for attribution only. The control still plays a′ under the original cap.

For each root calculate

```text
H = h − d                       extra completed plies
P_event = 1[v differs from z]   disagreement at matched depth
G = U(v) − U(a)                 benefit of the change in depth along R
D = U(v) − U(z)                 signed damage at matched depth
N = U(z) − U(a) = G − D         completed-move gain
I = [U(z′) − U(z)] − [U(a′) − U(a)]
Y = U(z′) − U(a′) = G − D + I   actual gain
```

All utility differences are expected-score percentage points (pp). Positive D means damage. Negative D means improvement. H and G can also be negative. If both engines always use the last completed move, I is zero. Otherwise measure I directly. An interrupted score can be a bound. Never feed that bound to U.

**Worked example.** R reaches 9, M reaches 10. U(a)=52, U(v)=57, U(z)=54. The extra ply gained 5 pp along R, the changed decision lost 3 pp at equal depth, and the completed result gained 2 pp. If U(a′)=53 and U(z′)=54, I=−1 and actual gain is 1 pp. Counting the changed move as a failure would miss the net benefit.

This decomposition is exact given the labels. Its interpretation depends on the control path. Equal nominal depth does not imply equal searched trees. Move ordering, history, late-move reductions, re-searches and transpositions can all change. G is a counterfactual measured along R. It does not isolate a universal causal price of one ply.

<a id="section-3"></a>

## 3. Why damage is a signed quantity

For a fixed level, margin, cap and population, define

```text
P = Pr(v ≠ z)
A = E[|D| given v ≠ z]
B = E[D] / E[|D|]
E[D] = P × A × B
```

P is frequency. A is the average magnitude given a changed decision, including moves tied by the judge. B is a dimensionless imbalance in [−1,1]. It measures whether the total magnitude is dominated by harmful or helpful changes. It is not the fraction of changes that are harmful.

For n equally weighted roots, with S₊ the sum of positive D and S₋ the sum of magnitudes of negative D,

```text
P̂ = number changed / n
Â = (S₊ + S₋) / number changed
B̂ = (S₊ − S₋) / (S₊ + S₋)
mean D = (S₊ − S₋) / n
```

If no moves change, mean damage is zero and A is undefined. If all differences are zero, B is undefined. Report missing ratios, never invent a sign. With unequal weights, use the same weights in every sum. For pooled cells take ratios of sums. Averaging separate B estimates gives a different estimand.

**Example.** In 100 roots, 10 moves change. Losses total 30 pp and improvements total 20 pp. P=.10, A=5 pp and B=.20. Expected damage is .10 pp per root. Clipping gains to zero would report .30 pp.

We tried one-sided loss max(D,0), squared downside max(D,0)², ordinary squared error and signed D|D|. They answer different questions. Symmetric noise raises both downside and MSE even if there is no mean cost. Signed squares overweight rare large events. For expected score, keep the signed mean. Use squared error to evaluate *forecasts of means*. If avoiding disasters matters separately, report Pr(D ≥ δ), Pr(D ≤ −δ), and both tail magnitudes. Fix δ and its units in advance. The early 25-centipawn threshold and the later 25-pp severity threshold are very different.

A useful stochastic description is Dᵢ = μ + εᵢ with E[ε]=0. For a fixed population B is a parameter. Its estimate varies with the sample. B may also differ between populations. Deterministic searches need no injected randomness for either phenomenon. A pruning improvement can be real according to the judge and still fail to repeat on a new sample.

<a id="section-4"></a>

## 4. How we measured the quantities

### 4.1 Positions and controls

The main Chilo panel used 10,000 archived self-play histories, one per opening, with 6,000 development and 4,000 validation roots balanced by phase. The sampling rules used plies since the supplied start and pieces including kings.

| Stratum | Rule |
|---|---|
| Opening | At most 20 plies and at least 26 pieces |
| Middlegame | At least 16 plies and 13–25 pieces |
| Endgame | 5–12 pieces |

We excluded duplicate positions, terminal or claimable game-over positions and positions with fewer than two legal moves. These bins define a diagnostic population. They do not reproduce the natural frequency of phases in games. Keep a separate representative sample if estimating a game-weighted effect.

Save the starting FEN, complete move history and reconstructed FEN. Reset the transposition table, search histories and other learned state between independent runs. Keep normal iterative-deepening state within a run. Freeze the binary, evaluator, compiler flags, hash size, thread count, tablebases, pruning settings, draw handling and partial-root policy. Chilo used g4-1450-900-12, a 24 MiB table, one search thread and no tablebases.

### 4.2 Search traces

The D3 grid used margins 0, 50, 100, 174, 300, 450, 600, 750 plus disabled. The 12 Chilo node caps in thousands were

```text
100  125  160  200  250  320  |  400  500  640  800  1000  1280
```

The design used direct searches at selected caps and reused completed prefixes for the intermediate grid. The three active anchors 0, 174 and 750 were measured across budgets. Five extra deep margins were withheld until forecasts were frozen. Direct 320k and 1.28M decisions were available for the final paired comparison.

Record cumulative nodes, move and score at each completed depth. In this Chilo build an iteration ending at exactly the cap can be rejected, so reconstructed prefixes use nodes **strictly below** the cap. Test Barbarossa's stop rule with actual direct searches. A budget may affect search decisions before it is exhausted. If prefixes do not agree, use direct runs. A longer trace cannot reconstruct the actual interrupted decision at an earlier cap.

Extend R through the largest required h, checking every previous completed prefix. In the final deep grid the control extension ceiling was 100M nodes. Two roots hit a depth ceiling and six lacked a sufficient control trace. Direct comparisons retained 10,000 roots. Matched-depth attribution used 9,992 common roots. Report coverage by phase, margin and split. Never subtract estimates from different samples to claim an identity.

### 4.3 Independent move grading

We used Stockfish 16 locally, one thread, 64 MiB hash, cold state and J=1M nodes **per forced move** for the main study. Earlier checks also used 200k and selected robustness checks used 6M. J is independent of C. Increasing J changes the measurement instrument. Increasing C changes the search being modelled.

1. Reconstruct the history. Check all root moves are legal.
2. Form the union of moves needed for nontrivial differences. Identical moves have zero difference. A score may still be needed for another comparison.
3. For each distinct move run a fresh restricted root search, equivalent to UCI `go nodes 1000000 searchmoves MOVE`. Verify the PV starts with MOVE. Preserve raw score, mate, depth, bound status and actual nodes. Investigate short searches and unresolved bounds.
4. Orient scores to the original root mover. For centipawns q use the same pinned python-chess implementation throughout, `100 * chess.engine.Cp(q).wdl(model="sf16", ply=board.ply()).expectation()`. This is 100 × (win probability + half draw probability). Map winning and losing mate to 100 and 0. Treat terminal draws explicitly.
5. Cache only by identical history, move and full judge contract. Keep different budgets separate. A restricted search values a selected move without requiring an oracle best move.

The WDL mapping compresses evaluations in already won or lost positions. The same cp swing can have different utility near equality and near saturation. Stockfish utility is an estimate, not the actual winning probability of Barbarossa. Retain raw cp and mate labels for sensitivity checks.

<a id="section-5"></a>

## 5. Candidate models and how to fit them

Use a separate fit for each added level r, conditional on its lower-depth settings. The shapes can be shared as hypotheses. Test shared parameters before imposing them. Below, H(m), G(m) and D(m) denote population means. P(m) denotes the mean disagreement indicator.

### 5.1 From work saved to usable depth

At fixed completed depth t, calculate total work savings S and effective one-ply growth b on the same roots.

```text
S(m) = 1 − Σ nodes_M(t,m) / Σ nodes_R(t)
b    = Σ nodes_R(t) / Σ nodes_R(t−1)
H_work(m) ≈ −ln(1−S(m)) / ln(b)
```

This follows from (1−S)bᴴ ≈ 1 if local node growth is geometric and savings persist over the added fraction of a ply. For b=2 and S=.20 the predicted gain is .322 plies. Require b>1. A ratio of totals emphasizes expensive roots. Check against the mean of actual h−d at equal caps. Integer iteration boundaries, extensions, search instability and interrupted work can all break the approximation.

We compared these shapes for the dependence on m, with amplitude a, scale s>0 and power q>0.

| Name | Formula |
|---|---|
| Inverse or hyperbolic | a / (1 + m/s) |
| Exponential | a exp(−m/s) |
| Square-root exponential | a exp(−√(m/s)) |
| Stretched exponential | a exp(−(m/s)^q) |
| Shifted power, also used for local risk | a (1 + m/s)^(−q) |

For a single cap start with inverse H. For P start with the square-root exponential. These are compact empirical choices. They assume decay toward zero with increasing margin. Individual searches need not be monotone. If empirical averages repeatedly violate the shapes on new data, retain measured points and investigate the cause.

### 5.2 How much is one more ply worth?

Measure R at successive completed depths j and j+1. Grade changed moves. Define V(j) as the mean of U(R at j+1) − U(R at j), including unchanged moves. Report the eligible count at each depth. Compare these models for the **increment**.

- Constant v, equivalent to linear cumulative utility.
- k_log ln((j+1)/j), equivalent to logarithmic cumulative utility.
- Linear increment a+bj, inverse a/j, and exponential a exp(−λ(j−4)).

For h>d sum V(j) from d to h−1. For h<d subtract the sum from h to d−1. This is an estimate based on observed transitions. The roots that happen to gain a ply may have different tactical difficulty from the roots used to fit V. Test the residual against measured G. The simpler approximation V(mean d) × H ignores this selection.

A direct alternative is G ≈ kH. For a prespecified calibration set of cells use k = Σ mean G / Σ mean H. This is a ratio of pooled effects, **not** the least-squares slope. Do not divide each root's gain by its depth change. If the total depth gain is near zero the ratio is unstable. Compare with direct G and zero gain. Keep k in pp per ply.

### 5.3 Damage and the objective

Early experiments fitted the one-sided mean L(m) using inverse and exponential functions. A smoother model for the signed mean separates its frequency, size and direction.

```text
D_model(m) = P(m) A(m) B(m)
N_model(m) = k H(m) − P(m) A(m) B(m)
Y_model(m) = N_model(m) + I_model(m)
```

Start with a constant A from changed decisions. Compare B=0, a common estimated B and a low-dimensional trend. A positive B penalizes changing the control decision. For a sensitivity analysis vary B over a plausible interval and show how the preferred margin changes. Refit the entire calculation in bootstrap samples to allow correlations.

**An identifiability trap.** With k>0, B=0, I=0 and decreasing H, this objective always chooses the smallest available margin. A good mean forecast from kH alone cannot identify a safe interior optimum. Treat it as a benchmark. Directly grade candidate decisions, include serious-loss constraints, and test the candidates in games. Conversely, if every credible finite margin loses against the control, disabled is a legitimate choice with incremental gain zero.

For two margins i and j, if A and B are common and partial effects cancel, the estimated break-even imbalance is

```text
B* = k [H(i) − H(j)] / {A [P(i) − P(j)]}
```

This is useful for judging whether better precision on B would change the decision. For P(i)>P(j), i wins the model comparison below B*. Reverse the inequality for a negative denominator. If the denominator is tiny, compare predicted gains directly. Do not interpret B* as an observed parameter.

### 5.4 Reproducible fitting recipe

1. Form one mean per development cell (level, fixed lower tuple, cap, margin). Use exactly the same histories across compared margins. Keep disabled separate. Include zero as an active anchor.
2. Fit per-cap H and P at three or more active anchors covering the useful range. For Chilo the anchors were 0, 174 and 750. Reserve intermediate margins for interpolation checks.
3. For each shape f with f(0)=1, set a to the observed zero-margin mean in the anchored fit. Alternatively fit a=Σ fᵢ yᵢ / Σ fᵢ². Select parameters minimizing Σ(yᵢ−a fᵢ)². Chilo scanned 151 logarithmically spaced scales from 10 to 10,000 native units and 31 powers from .25 to 1 for the stretched exponential. Rescale the grid for a different evaluator. Report boundary fits and enforce 0≤P≤1.
4. Predict across budgets with x = mean completed **control** depth minus a fixed centering depth. Fit linear amplitudes against x. Compare constant scale, linear scale and log-linear scale. A log-linear scale remains positive. Avoid extrapolating linear amplitudes to negative values or invalid probabilities.
5. For k, A and B use ratios of sums of cell means on the training anchors. In particular A=Σ mean |D| / Σ P and B=Σ mean D / Σ mean |D|. Use the same cell weights throughout. Fit the partial term only if it improves held-out actual-move forecasts.
6. Score each forecast on validation roots with RMSE = √mean((predicted cell mean − observed cell mean)²). Also report signs, ranking, regret of the selected setting and direct paired differences. Low RMSE near zero can coexist with poor selection.
7. Test three transfers separately: new roots, omitted margins and deeper budgets. Freeze predictions before uncovering extra measurements. Compare simple baselines against more flexible fits. Keep a fresh confirmation population after repeated exploratory use of validation data.

<a id="section-6"></a>

## 6. Which formulas have empirical support?

### 6.1 D1 and D2

An early study used 2,000 development and 1,200 validation roots, depth-10 work measurements and equal-budget searches at 200k, 500k and 1M Chilo nodes. The following fitted curves are historical examples in native Chilo units.

| Quantity | D1 versus disabled | D2 versus D1=250 |
|---|---|---|
| H | .25167 / (1+m/338.99) | .47948 / (1+m/234.44) |
| One-sided L in pp | .49865 exp(−m/63.98) | .48129 exp(−m/548.36) |
| RMSE of work-derived H | .00555 | .02189 |
| RMSE of inverse H | .01124 | .02302 |
| RMSE of exponential H | .01431 | .02517 |

The work-derived estimate was competitive. Logarithmic cumulative value narrowly beat linear at the 1M judge, with uncertainty overlapping. The D2 downside fit overestimated all three validation points. Do not transplant the downside curves as estimates of signed D.

### 6.2 D3, conditional on 250/300

The component fit used 5,998 development and 3,998 validation roots after exclusions. With x = mean completed D2 control depth − 9, observed mean depths 7.32–10.78, the working **population** formulas were

```text
H(m,x) = (.20550 + .02021 x) / (1 + m/294.04)
s(x)   = 428.58 exp(.63834 x)
P(m,x) = (.12453 + .01571 x) exp(−√(m/s(x)))
V(j)   = .51658 exp(−.168 (j−4)) pp per additional ply
```

The V curve describes D2 adjacent transitions from depths 4 through 11. Its validation RMSE was .1362 pp, close to linear increments at .1358 and better than flat at .2263. Multiplying V by H did not give the best net forecasts. A population relation with mean depth is not a rule to change the margin at each node using that node's ply.

On the 36 anchor cells, development versus validation gave k=.461 versus .263 pp/ply, A=5.00 versus 4.20 pp, B=+.111 versus −.059. This difference is material to any predicted optimum.

The following errors are from predicting five additional margins at 1.28M before reading their results. Smaller is better within each column.

| Method | H RMSE, plies | P RMSE, probability |
|---|---:|---:|
| Transfer shallow shape, recalibrate amplitude at zero | .02255 | .02879 |
| Refit inverse H or stretched P at deep anchors | **.01601** | .00977 |
| Fixed square-root power for P, deep anchors | — | .00913 |
| Continuous depth trend above | .02025 | **.00575** |

An error of .00575 in P is .575 percentage points of disagreement. The depth trend helped P more than H. A free stretched shape performed similarly to the simpler choices on some shallow tests. There is no evidence for a unique universal functional form.

| Predicted gain | Completed N RMSE, pp | Actual Y RMSE, pp |
|---|---:|---:|
| V(mean d) H − PAB | .09112 | .07828 |
| kH − PAB | .05738 | **.04835** |
| kH | **.04263** | .04918 |
| Zero | .06300 | .05164 |

The actual forecasts assumed zero differential partial effect. The small gap between the two kH variants gives little reason to choose one on this evidence alone.

**Worked observation at 1.28M.** For D3 margin 50 on 9,992 common roots, H=.20847, P=.12620, A=4.59239, B=.11364. Their product PAB≈.06586 pp. Measured G=.09915 pp, hence N=.03329 pp. At margin zero, H=.23639, G=.09118, D=.00586 and N=.08532. Greater average depth did not buy proportionally greater G. On all 10,000 direct decisions the 50-minus-zero difference was −.0553 pp, 95% interval [−.1309,+.0212]. The ranking is uncertain.

<a id="section-7"></a>

## 7. Local pruning risk, distance from root and the horizon

### 7.1 A local experiment that does not alter the tree

Disable the gate under study and observe eligible moves in the unmodified traversal. Immediately before searching each eligible move record the current α, gap, r, p, iteration, move index and search context. After the ordinary search including applicable re-searches, record whether the move raised the **original** α. Save child nodes consumed. Use finite windows and distinguish bound types. Validate that instrumented and uninstrumented searches agree.

For gap bin x at depth r, let nᵣ(x) be eligible visits and yᵣ(x) the number of raises. Then

```text
p_local(x,r) = Pr(raise | eligible, gap x, r)
risk_per_cut(m,r) = Σ[x≥m] yᵣ(x) / Σ[x≥m] nᵣ(x)
expected_missed_count(m,r) = Σ[x≥m] nᵣ(x) p_local(x,r)
```

These describe a counterfactual on the observed tree. The point risk at the margin, average risk among all skipped moves, and number of possible misses are three different quantities. A local raise can be a bound. It does not imply a weaker root move.

For rare raises we fitted Poisson counts with mean nᵣ(x) p_local(x,r) and compared held-out Bernoulli log loss using five folds grouped by whole root within phase. The fit used exact integer gaps 0–999 and excluded the pooled overflow bin. Gaussian, exponential, Student-t, stretched exponential and Lomax tails were tried. A compact working fit was

```text
p_local(x,r) = aᵣ (1 + x/bᵣ)^(−qᵣ)
```

| r | aᵣ as percent | bᵣ | qᵣ |
|---|---:|---:|---:|
| 1 | 2.912 | 293.3 | 8.142 |
| 2 | 2.203 | 182.4 | 3.144 |
| 3 | 1.384 | 200.6 | 3.144 |
| 4 | 1.629 | 210.3 | 3.144 |
| 5 | 1.222 | 254.4 | 3.144 |

Divide column two by 100 for probability. The split Lomax fit gained about 401 nats over exponential. Fully independent powers gained 409, a small uncertain improvement over the split. These estimates came from only 94 complete histories despite millions of visits. This is a **local** model. Do not insert it as P in the root damage formula.

### 7.2 Why D1 needs a separate check

In Chilo an eligible D1 quiet move enters quiescence search (QS) immediately. At gaps ≥250 there were 51 raises among 6,036,600 visits. Replaying the same children with three more plies retained 37 of the 51, lost 14 and produced 3,909 new raises. The original α and sampled sites remained fixed. A deeper search is another measurement, not a proof of the true value.

In an HCE engine, inspect the transition between static evaluation, QS and full search. Compare the original result, fresh QS, then +1, +2 and +3 plies with the original window and a clean state. Record retained, lost and newly appearing raises. Replay the parent with sibling moves as well when ordering matters. An apparent rescue at the child may be irrelevant after another sibling is searched. Keep D1 separate unless held-out evidence supports pooling.

### 7.3 Why distance weighting did not solve the allocation problem

A random skipped move often changes nothing locally. To estimate propagation conditional on an error, a separate intervention changed a bound at a sampled site and measured root score or move changes by p. This intervention is different from real FP. An approximate propagation curve was exp(a + bp), with a fitted per-ply multiplier exp(b)=.784, interval [.686,.866], in one FP-on study.

The proposed risk index summed hypothetical missed raises times exp(bp) by level. Gross work was the sum of child nodes behind hypothetical cuts. We fitted exponential, shifted power and monotone piecewise cubic (PCHIP) curves. Under additive, smooth risk Rᵣ and saved work Wᵣ, maximizing total W at fixed total R would equalize Wᵣ′(mᵣ)/Rᵣ′(mᵣ) at interior solutions. Boundaries need separate checks.

That logic requires comparable interventions, additive costs and a valid measure of root harm. Cuts can overlap, remove descendants, change ordering and alter later iterations. A flip sampled among surviving cutoffs is not representative of the moves FP would hide. Gross child work can be counted more than once. Accurate interpolation of the risk index does not fix those assumptions.

**Counterexample.** The resulting aggressive trial [30,0,0,0,0] reached 9.313 versus 8.717 reported plies on the first opening searches, yet lost **103.28 ± 13.07 Elo** over 1,430 games at 10+0.1 against [0,51,174,501,752]. This motivated direct equal-depth attribution and sequential calibration. Distance remains worth measuring. A universal exponential risk allocation is unsupported.

<a id="section-8"></a>

## 8. Sampling noise and rare tactical positions

### 8.1 Estimate uncertainty at the level of independence

Use a paired bootstrap. Within each phase and split, draw the same number of roots with replacement. For each drawn root retain all its margins, caps, judge labels and both sides of every comparison. If related histories share an opening, resample entire opening families instead. A thousand positions from a few games are not a thousand independent observations.

Chilo commonly used 4,000 draws and the 2.5th and 97.5th percentiles. Compute the difference between candidates **inside** each draw. Recompute ratios from sums. For forecast errors conditional on frozen coefficients, hold the forecasts fixed. For uncertainty in the optimizer repeat fitting and selection inside each draw, then evaluate on independent roots. Report how often the optimum lies at zero, at the grid edge or at disabled.

On the 9,992-root deep grid, pooled B=.0374 with interval [−.0497,.1197]. Across eight margins at 1.28M the observed range was .140. Under a centered common-B bootstrap the median range was .150. To reproduce this comparison subtract each margin's observed B from its bootstrap B and take max minus min within each draw. A common shift cancels. Tests of equal B did not distinguish margins, node budgets, phase or achieved depth reliably. Failure to detect a difference does not establish equality.

### 8.2 Investigate the tails before expanding the sample

The 48 budget-by-margin cells produced 2,577 observations with |D|≥25 pp, concentrated in 275 roots and just 335 distinct within-root ordered move comparisons. Of 229 comparisons with both moves already graded at 6M nodes, 226 retained direction and 175 remained severe in that direction. Coverage was selective. Severe roots occurred in 3.51% of openings, 3.21% of middlegames and 1.53% of endgames.

A concrete example, White to move in endgame-0778:

```text
8/7p/1Pk1pp2/p4p2/P1KP1P2/6P1/8/8 w - - 1 41
```

The matched control chose 41.b7 Kxb7 42.Kb5 h5 (−455 cp at 6M). The pruning side chose 41.d5+ Kxb6 42.dxe6 Kc6 43.e7 (+610 cp). The check is the resulting **root decision**. It was not the quiet move skipped inside the tree. The example shows why an improvement must retain its sign. It does not prove which internal cut caused it.

Development B was +.110 and validation B −.075. About 69% of that observed difference came from severe cells. Removing the ten most influential severe roots per split moved validation to −.016 and development to +.106. Keep these roots in the primary estimate. Report sensitivity to deletion, repeat grading and deduplication separately. Repeated cells answer the weighted budget question. Unique move pairs answer a different question about diversity.

A separate 19,998-root study of D3 zero also showed cohort sensitivity. At 1.28M the primary opening-disjoint cohort gave B=.030 [−.108,.167], while the supplemental cohort gave .211 [.103,.315]. Different sampling and repeated opening families matter. More data from a biased source can give a precise answer to the wrong question.

### 8.3 How large a study?

With n independent roots and paired bootstrap standard error SE for a planned contrast, approximate the total required for two-sided 5% significance and 80% power at effect size Δ by

```text
n_required ≈ n (2.802 SE / Δ)²
```

For Chilo, detecting B=.10 versus zero for one 1.28M policy required about 30,000 roots. Detecting a difference of .10 between margins 50 and zero required about 33,000. Halving the target effect roughly quadruples the sample. These estimates assume similar populations and judge noise and one planned test. Estimate SE again for Barbarossa. Use a small pilot for instrumentation and range selection, not for precise tail probabilities.

<a id="section-9"></a>

## 9. A practical experiment for Barbarossa

This section is a proposed transfer protocol. No Barbarossa measurements are assumed beyond the reported geometric progression.

### 9.1 Establish the HCE scale

1. Print the actual internal margin table and the exact predicate. Confirm indexing, score orientation, integer rounding, pawn units, tapered evaluation, endgame scaling and any adjustment made between evaluation and comparison with α. A UCI score displayed in cp may differ from the internal score.
2. On representative histories log the distribution of x at each level, by phase and node type. Count eligibility, cuts and available children. Check whether the incumbent threshold is almost never reached or already skips nearly every eligible move. Report tied scores and gaps exactly at the threshold. HCE quantization may make several margins identical in effect.
3. For comparisons across evaluators display margins in pawn units or relative to a robust spread of x. Use the actual internal integers for the search. If evaluation is tapered, preserve the current phase interpolation during the first experiment. Refit all curves before considering a phase-specific policy.
4. Verify the untouched binary against the instrumented build with logging disabled and enabled. Require matching search decisions, nodes and pruning counters on deterministic checks. Confirm FP disabled makes zero cuts while all other pruning stays unchanged.

### 9.2 Test the geometric assumption directly

Write the incumbent as mᵣ = round(a₀ 2^(r−1)), for r=1,…,R. Use the actual stored values for the control if rounding differs. Consider the following nested alternatives.

| Family | Parameters | Question |
|---|---|---|
| Incumbent | none | What does the current engine achieve? |
| Fixed ratio | mᵣ = round(a 2^(r−1)) | Is the scale wrong? |
| Free ratio | mᵣ = round(a q^(r−1)) | Does the evidence support q=2? |
| Separate frontier | m₁=u, mᵣ=round(b q^(r−2)) for r≥2 | Is QS the exception? |
| Free by level | m₁,…,mᴿ, each optionally disabled | Is there useful structure beyond a progression? |

A concrete first grid for positive a₀ uses a/a₀ in {.5,.75,1,1.25,1.5} and q in {1.5,1.75,2,2.25,2.5}. These are pilot choices. Check the resulting high-depth margins before running. Deduplicate identical integer tuples. If a₀ is zero or the first margin is separately defined, parameterize by a positive middle margin mₖ and use mᵣ = round(mₖ q^(r−k)). A middle anchor also lets one change the slope while holding a central threshold fixed. Include the exact incumbent and a disabled control even if they fall outside the grid.

Do not force a geometric law through settings that include individual zeros or disabled depths. Treat those as distinct policies. Enumerate discrete choices in measured support. A free-ratio fit is useful only if it improves held-out performance enough to justify the extra freedom. Report the range of q with practically indistinguishable results.

### 9.3 Run two complementary comparisons

**A. Preserve the current engine.** Sweep the scale at q=2, then vary q around the best supported scale. Compare actual complete tuples against the incumbent. Also perturb one level at a time around the incumbent to estimate sensitivity in its current context. This is the shortest route to answering whether Barbarossa's progression should change.

**B. Rebuild from disabled.** Begin with all FP disabled. For r=1 through R, fix lower levels, enable only the next level and compare to that stage's control. Use zero, disabled, the incumbent margin and several values below and above it. For example, try .25, .5, 1, 1.5 and 2 times the incumbent level, adjusted to cover distinct gap quantiles. If zero is the incumbent, choose nonzero quantiles directly. Evaluate H, P, A, B, G, D, I and Y. Retain the control when extra pruning is unsupported.

After the last level, revisit lower margins in the full tuple. Sequential search is greedy. It can miss interactions. For adjacent levels i and j test a common baseline, baseline+i, baseline+j and baseline+i+j. The interaction on paired roots is

```text
interaction = Y(i+j) − Y(i) − Y(j) + Y(baseline)
```

Use the same reference for all terms. A significant interaction argues against adding independently estimated gains. Compare the best sequential tuple directly to the best geometric tuple and the original.

### 9.4 Suggested staging when computation is limited

| Stage | Suggested starting size | Decision |
|---|---:|---|
| Instrumentation | 100–300 diverse histories | Verify parity, exposure, timing, terminal cases and cap semantics |
| Screening | 1,000–3,000 development roots | Eliminate duplicate and ineffective settings, locate useful scales |
| Model comparison | About 10,000 independent roots if feasible | Compare families on held-out roots and margins, estimate uncertainty |
| Confirmation | Size from paired SE and target effect | Grade a few frozen policies on fresh opening families |
| Games | Size from paired game variance | Test the actual strength claim |

Choose at least three Barbarossa budgets from short, typical and long searches in real games. Record depth distributions. For D5 ensure the control reaches well beyond five plies on a substantial fraction of roots and log actual D5 opportunities by ply. A depth-5 iteration cannot represent D5 far from the root. Do not compare engines by raw node count across implementations.

Run the control and a few anchors first. Cache the union of required judge moves. Use deeper grading on all severe disagreements and a random sample of ordinary disagreements. To estimate an overall deeper-judge effect from selective sampling, record inclusion probabilities and weight appropriately or use an independent representative subsample. Keep confirmation data sealed while choosing models.

<a id="section-10"></a>

## 10. Implementation checklist and pseudocode

### Minimum data to keep

| Record | Fields |
|---|---|
| Run | Source revision, build flags, executable and evaluator digests, options, enabled depths, exact integer table, reset policy, seed, budget, stop rule |
| Root | Root ID, opening family, split, phase, starting FEN, moves, final FEN, ply, piece count, sampling weight |
| Search | Root ID, policy, cap, completed trace of depth/nodes/move/score/bound, actual move, total nodes, partial flag, depth ceiling, elapsed time |
| Local diagnostics | Iteration, r, p, node type, move index, α, β, E, gap, eligibility, would-cut, searched outcome, child work |
| Judge | Root ID and history digest, move, judge contract, J, cp or mate, score orientation, bound, PV, nodes, depth, utility |
| Analysis | Matched moves a/v/z/a′/z′, depths d/h, H, disagreement, G, D, N, I, Y, coverage and exclusions |

For long runs write a checksummed checkpoint per complete root or search, verify the input contract on resume, reject duplicate jobs and keep the raw records. Preserve the mapping from node counts to completed iterations. Cache a continuation only when the earlier trace agrees exactly.

### Per-root calculation

```text
for each history i:
    R = cold_search(control, history=i, cap=C)
    candidates = [cold_search(m, history=i, cap=C) for m in grid]
    ref = completed_trace(R)
    if any candidate finishes deeper:
        ref = extend_control_to_max_depth_with_prefix_check(i, R, candidates)

    for each M in candidates:
        a, d = R.last_completed_move_and_depth
        z, h = M.last_completed_move_and_depth
        a1, z1 = R.actual_move, M.actual_move
        Y = utility_difference(i, z1, a1)
        save_direct(i, M, Y)
        if ref lacks h:
            flag_missing_attribution(i, M)
            continue
        v = ref.move_at_depth(h)
        H = h - d
        change = integer(v != z)
        G = utility_difference(i, v, a)
        D = utility_difference(i, v, z)
        N = utility_difference(i, z, a)
        I = utility_difference(i, z1, z) - utility_difference(i, a1, a)
        check_close(N, G - D)
        check_close(Y, N + I)
        save_components(i, M, H, change, G, D, abs(D), N, I, Y)
```

Here utility_difference returns exactly zero for identical moves and otherwise subtracts two cached utilities in the stated order. Handle missing first iterations separately. A short control extension leaves Y available. Never fill a missing D with zero.

### Invariants worth testing before a large run

- Identical policies with identical reset state yield zero paired differences.
- If h=d, then v=a and G=0. If v=z, D=0 even when the internal scores differ.
- Disabled levels make zero cuts. Log actual cuts separately from hypothetical eligibility.
- At a fixed unmodified traversal the hypothetical cut set shrinks as m rises. Across fresh searches node counts and move changes need not be monotone.
- A different label for the same history, move and judge contract triggers a reproducibility check.
- Counts of distinct histories, distinct move pairs and repeated grid observations are reported separately.

<a id="section-11"></a>

## 11. From an offline model to playing strength

### What the Chilo matches established

These historical comparisons used g4-1450-900-12 at 10+0.1. Later levels were disabled in the incremental matches.

| Candidate against control | Games | Elo estimate and reported uncertainty |
|---|---:|---:|
| D1=250 against FP off | 1,680 | +20.91 ± 12.24 |
| Add D2=300 to D1=250 | 4,488 | +29.80 ± 7.40 |
| Add D3=0 to 250/300 | 3,840 | +6.79 ± 8.20 |
| [30,0,0,0,0] against [0,51,174,501,752] | 1,430 | −103.28 ± 13.07 |

D2 reached the positive sequential boundary. The capped D3 result remained inconclusive. The last row is a warning against extrapolating small changes to aggressive joint pruning. These experiments do not establish the optimality of the selected numbers.

### A prospective test

The four-day Chilo series was still running at this report date. It compares adding D4=376, then D5=752, then the full [250,300,0,376,752] against [0,51,174,501,752]. Controls are 240k nodes per move on one host and 40+0.4 on the other. The provisional depth-only benchmark predicts +1.75, +.35 and −8.07 Elo respectively. It uses 96 cold roots and a very uncertain conversion of 6.79/.2016 ≈ 33.68 Elo per additional ply. This mixes controls and ignores damage. It is a forecast to test, not a constant for Barbarossa.

Expected utility change per decision cannot be converted directly into game Elo. Moves in a game are dependent and positions depend on the policy. For a measured game score fraction s, conventional Elo is 400 log₁₀(s/(1−s)). This formula applies to the actual game score. Do not apply it to a per-root utility difference or multiply that difference by the average number of moves.

For Barbarossa freeze predictions and a zero-effect benchmark before starting games. Use randomized openings without replacement, swapped colors and fresh games. For several comparisons, reuse the same opening sample within a control to reduce noise. Estimate uncertainty using complete pairs, or resample whole opening families jointly across comparisons. Keep node and timed controls separate. Use a prespecified fixed length or a valid sequential design. Do not choose the stopping point from a promising intermediate Elo.

Afterward compare prediction errors, effect signs and rankings. Check the actual reached depths, time losses, partial decisions and game phase mix. If enough independent contrasts accumulate, fit an empirical mapping from offline metrics to match results and test on later contrasts. A single match cannot identify a slope, an intercept and a damage coefficient. Archive games for later position sampling and keep related opening families together across splits.

<a id="section-12"></a>

## 12. Reproduction map

Source snapshot for the following paths is the Chilo repository, experiment branch `exp/futility-root-distance`, commit `62ec2bd`. The measured engine used source `538d147913cd2ff41d42fb630dfbdec3278a6b99` with the campaign's piece-value patch. Historical binaries and data contracts remain authoritative. Paths below are relative to the repository root.

| Topic | Evidence or implementation |
|---|---|
| Local risk, propagation, FP30 rejection, D1/D2 fits, QS replay | `experiments/futility-root-distance.md` |
| Sampling, histories and phase rules | `experiments/cloud-10k/pool.py` |
| D3 measurements, validation, deeper judging and independent cohorts | `experiments/cloud-10k/analysis/README.md` |
| Trace conversion and shape fitting | `experiments/cloud-10k/analysis/component_import.py`, `component_fit.py` |
| Frozen predictions and deep-grid validation | `predictions-1280k.json`, `grid_check.py` in the same analysis directory |
| Clustered noise and exceptional roots | `grid_noise.py`, `grid_tail.py` in the same directory |
| Four-day protocols and pre-match forecasts | `experiments/cloud-10k/four/README.md` |

The historical importer assumes the Chilo grid, stop semantics and evaluator identity. For Barbarossa replace the trace adapter, policy metadata and score conventions. Retain the accounting tests and independently verify the fit on a small hand-calculated panel.

**Decision rule for the first Barbarossa trial.** Keep ratio two unless a different scale, ratio or separate D1 setting gives a reproducible advantage on reserved histories and earns its place in games. If two policies are indistinguishable, report that uncertainty and retain the simpler incumbent.
