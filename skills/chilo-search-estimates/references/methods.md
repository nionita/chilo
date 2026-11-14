# Estimation methods and helper commands

All commands below calculate from existing evidence. They do not run engines.
Run the helper with ordinary Python 3; no NumPy, SciPy or training environment
is needed. Optional `--output PATH` creates a fresh report and refuses overwrite.

## Paired node budgets and branching

`branching --low LOW.jsonl --high HIGH.jsonl` consumes one JSON object per root.
Each needs `index`, `fen`, `policy`, `node_budget`, `completed_depth`, and
`last_completed_iteration_nodes`. Preserve occurrence order and duplicate FENs;
indices must be unique. Do not intersect away missing/incomplete roots.

The low/high files must describe the same policy and artifacts at two increasing
budgets. Adjacent `manifest.json` files in the session's measurement format are
verified when available: `source_commit` plus `frozen_files` hashes, including
matching `artifacts/` entries. This verifies artifact identity, not every possible
runtime condition. Check TT reset/reuse and actual option selection separately.
When high-budget rows include `iterations` (depth/nodes and optional scores), the
helper checks the low-budget completed prefix against that trace. Hashes of the
record files and calculator are retained in the output.

For each root with positive depth gain:

    b_i = (N_high_completed / N_low_completed) ** (1 / (d_high - d_low))
    cost_based_b = exp(mean(log(b_i)))

N is cumulative iterative-deepening cost through the last completed iteration,
not the requested cap. Rows with zero gain remain in the report but have no
per-root b estimate. A coarse alternative is:

    budget_based_b = (cap_high / cap_low) ** (1 / mean_paired_depth_gain)

Integer depth thresholds, unfinished iterations, selective pruning, TT behavior
and near-trivial endings complicate these estimates. Neither is legal-move
branching or a universal constant. Do not subtract marginal depth medians to
obtain the median paired gain. The helper retains all primary results and shows
sensitivity without the largest depth-gain case, plus piece-count strata.

Example, using the frozen files from this session:

```sh
python3 skills/chilo-search-estimates/scripts/estimate.py branching \
  --low build/measurements/lmr-depth-120k-20261114T113818Z/baseline.jsonl \
  --high build/measurements/lmr-depth-480k-20261114T114317Z/baseline.jsonl \
  --bootstrap 2000 --seed 20261114 --output /tmp/baseline-branching.json
```

Optional bootstrap intervals resample positions and are exploratory. They do not
account for whole-game clustering or measure significance between policies. For
that comparison, pair the same advancing root IDs in both policies and bootstrap
the within-root log-b difference. Keep non-advancing cohorts and denominators
visible; independent bootstrap intervals cannot substitute for paired comparison.

## Expected SPRT duration

The helper models a **normalized** SPRT and requires `--gain-scale ordinary` or
`normalized`, plus `--elo0` and `--elo1`. `--alpha` and `--beta` default to .05.
For ordinary gain e, use observed variance v of pair-average scores
0, .25, .5, .75, 1 (not the variance of pair totals 0..2):

    score = 1 / (1 + 10 ** (-e / 400))
    C = 800 / ln(10)
    normalized_gain = (score - .5) * C / sqrt(2*v)

Pass `--pair-variance V` or `--reference-results RESULTS.json` containing
`pair_score_variance`. The conversion holds that variance fixed as an explicit
planning assumption. Draw rate alone does not capture paired-opening covariance.

For the Brownian first-passage approximation, define:

    lower = ln(beta / (1-alpha)); upper = ln((1-beta) / alpha)
    gap = elo1-elo0; h = (2*gain-elo0-elo1)/gap
    variance_rate = (gap/C)**2; drift = h*variance_rate/2
    a = -lower; b = upper
    P(H1) = (1-exp(-h*a)) / (1-exp(-h*(a+b)))
    E[games] = (P(H1)*upper + (1-P(H1))*lower) / drift

At zero drift use `P(H1)=a/(a+b)` and `E[games]=a*b/variance_rate`.
For symmetric .05 errors this agrees with section 3 of
[Michel Van den Bergh, Comments on Normalized Elo](https://www.cantate.be/Fishtest/normalized_elo_practical.pdf).
The adopted likelihood implementation is in the repository's
`match_statistics.cpp`; this helper estimates duration, not exact finite-sample
GSPRT likelihoods or decisions.

```sh
python3 skills/chilo-search-estimates/scripts/estimate.py sprt \
  --gain-scale ordinary --gain 5 --gain 10 --gain 20 --elo0 0 --elo1 5 \
  --reference-results /path/to/frozen/run/results.json --output /tmp/sprt-estimates.json
```

Games are individual games, not opening pairs. Expected stopping duration is
uncapped and may terminate at either boundary. A configured game cap may leave
results inconclusive. Do not report expected duration as a guaranteed H1 count,
a 95% fixed-length sample size, or proof that a candidate is not worse. True gain
is hypothetical; higher-budget variance and strength may differ.

## Runtime projection

```sh
python3 skills/chilo-search-estimates/scripts/estimate.py runtime \
  --reference-results /path/to/frozen/run/results.json \
  --reference-nodes 120000 --target-nodes 480000 --games 7000 --workers 1 \
  --output /tmp/runtime-estimate.json
```

The reference must provide summed `game_elapsed_ms` and individual `games`
(or `completed_games`). Divide summed game time by games to obtain seconds/game.
Then multiply by node-budget ratio and requested games, and divide by workers.
Concurrency scaling assumes identical per-worker throughput, not merely spare
logical CPUs. Preserve pauses, startup overhead and calendar elapsed time as
separate quantities rather than silently including them in a per-node model.

## Regression anchors from 2026-11-14

These are historical checks, not current-server benchmarks:

- Cloud reference: 13,510 games and 169,943,833 summed game-ms, or 12.5791 s/game.
- Normalized [0,5], alpha/beta .05, true gain +10 normalized: about 9,475 games.
- True +10 ordinary with pair variance 0.0763092174505712: normalized gain
  12.7952 and about 6,905 expected games; roughly 24.1 hours at the reference
  120k rate and 96.5 hours under linear 480k projection.
- The same 100 fresh-TT roots at 120k/480k gave cost-based branching about
  1.884 (conservative) and 1.833 (PV-before); one PV-before root did not advance.
  A three-piece ending at index 42 gained 25/31 plies and distorted mean gains.

Use these to catch games/pairs, Elo-scale, completion-cost and outlier mistakes.
Do not reuse their numerical assumptions for a changed engine, net or time control
without identifying that as a hypothetical projection.
