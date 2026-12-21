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
