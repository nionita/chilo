---
name: chilo-search-estimates
description: Estimate Chilo search-depth growth, effective branching factors, SPRT stopping games, and match runtime from recorded node/depth measurements or match results. Use for search-budget and experiment-duration planning; keep outcome analysis and match launch decisions separate.
---

# Chilo search estimates

Use explicit inputs and reproducible calculations to answer how deep a node
budget searches or how many games/hours a hypothetical experiment might need.
Read [methods and examples](references/methods.md) for the requested calculation.
The standard-library helper is `scripts/estimate.py`; `--help` lists its modes.

- Prefer recorded evidence over guessed branching or game rates. Pin the source,
  executable, net, ordered positions, policies, budgets and TT reset/reuse regime
  before interpreting a comparison. Keep development and held-out evidence distinct.
- The helper reads evidence and writes optional fresh JSON reports. It never
  starts engines, transfers packages, schedules jobs or changes match contracts.
  New measurements need a user request defining their budget; use existing
  measurement tools and preserve their frozen runners/receipts. A request for
  an estimate alone does not authorize a measurement run.
- For depth/branching, pair identical root occurrences and search settings across
  budgets. Use completed depths and cumulative costs through completed iterations,
  excluding interrupted-iteration work. Show depth distributions, paired gains,
  no-gain counts and sparse-ending outlier sensitivity. Cost-based effective
  branching and cap/depth approximations are different estimators. Report both
  definitions if using both. Never replace undefined zero-gain values with infinity.
- Verify available frozen manifests. The helper marks inputs without both
  manifests as unverified; that is not a compatibility pass. Inspect missing
  lineage/settings before making engine-relative claims. For different policies,
  compare matched roots with paired uncertainty; two point estimates alone do
  not establish a different branching factor or a rounding explanation.
- For SPRT, require the gain's Elo scale and explicit hypothesis bounds. Ordinary
  Elo needs observed pair-score variance to convert to normalized Elo. Use current
  requested bounds; new Chilo cloud screens normally use normalized [0,5], local
  timed SPRTs [0,2], alpha/beta .05. Never change an existing frozen run to apply
  a newer default. Expected stopping games are not a fixed game cap, guaranteed
  H1, or a non-inferiority claim.
- For runtime, use measured summed game time per game, not a mixture of calendar
  time, pauses and CPU time. Scaling with node budget and workers is conditional
  on similar game length and per-worker throughput. Different node budgets may
  change draw rates, paired variance and true strength; keep those assumptions visible.
- Keep node savings, nominal depth, hypothetical Elo and measured playing strength
  separate. For resource planning, show a few explicitly hypothetical gains rather
  than converting a node-saving percentage directly into Elo.

Return a compact comparison and the assumptions that matter, with a link to the
JSON report and input hashes when saved. Round estimates appropriately; keep raw
numbers and formulas in the report. Respect requests to ignore timing and to run
measurements sequentially at low priority. Do not expand a requested node-budget
ladder or start a longer match merely because another budget might be useful.
