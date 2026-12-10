# Partial root results on search interruption

Status: Adopted for ordinary UCI play on `develop` on 2026-11-29.

## Comparison

The experiment uses the completed root moves from the deepest iteration reached when a deadline, node limit, or UCI stop interrupts search. Ordinary root ordering already puts the previous iteration's best move first. If that move has yet to finish, the search keeps its previous result. A challenger must finish any required full PVS re-search before it can take over.

The original control was `search-03-checking` (`experiments/profiles/search-03-checking.json`, SHA-256 `a552ada2d19ad4fd4cf7e3bf675fa4fb8fd58fa63f4cc522fc72685b7b72f6a1`) on the `da9536e` framework. For a matched comparison on one binary, set `PartialRootResult` to `false` for the control and `true` for the candidate. Engine API callers select the mode through `SearchLimits::usePartialRootResult`.

A partial result reports the selected depth, score lower bound, and PV. `completedNodes` still ends at the last complete iteration, while `nodes` includes the interrupted work. The root TT exact store requires a complete iteration. Full-root score collection, training sample hooks, and futility-margin tracing retain their existing completion rules.

## Correctness checks

- The release and state-validation engine suites passed, including perft, position restoration, and the search-entry tests.
- Fixed-node tests use the position after `1. e4 c5` with the embedded net. At 104 nodes the previous depth survives. At 105 nodes the previous best has a depth-two score. At 415 nodes `d2d4` is still in its full re-search and `d2d3` is selected. At 435 nodes `d2d4` is accepted. With the option off, the 435-node search returns the depth-one result. Both settings agree when depth two completes.
- UCI checks covered the default, both explicit settings, `go movetime`, game clocks, and asynchronous `stop`. When a partial result was published, the final `lowerbound` PV began with the announced `bestmove`.

## Adoption

The operator adopted [search-05-partial-root](profiles/search-05-partial-root.json) as the UCI baseline. It inherits `search-04-see-checks`. `PartialRootResult` defaults to `true`, and `SearchTrace` remains available with default `false`. Historical timed profiles that omit the setting resolve it to `false`. Training and diagnostic callers retain their completed-iteration contracts.

- The direct 10+0.1 match against the pre-change engine finished 68 wins, 64 draws, and 68 losses in 100 pairs, 50.00% and 0.00 ±34.50 Elo. Its evidence is in `~/fastchess/matches/chilo-partial-root-vs-old-10plus01-100pairs-20261129/`.
- The traced Barbarossa matches on `f10c6e1` scored 2 wins, 2 draws, and 8 losses at 30+1 and 12 wins, 18 draws, and 30 losses at 60+1. They sampled actual decisions against an external opponent. The 60+1 search audit reproduced 330 of 344 partial selections from losses, including all 28 changes of the played move. Every verified selection matched the highest completed root score. All 14 remaining original traces kept the previous best. The reports and raw UCI evidence are under `~/fastchess/matches/chilo-partial-root-trace-vs-barbarossa-30plus1-6pairs-20261129/` and `~/fastchess/matches/chilo-partial-root-trace-vs-barbarossa-60plus1-30pairs-20261129/`.
- The adoption follows the operator's decision after these audits. The direct match remains inconclusive on strength, and the Barbarossa games compare different engines.

## Fixed-node selfplay

Native match configurations can set `partial_root_result` under each player's
`parameters`. The default is `false`. The cloud profile preparer passes
through the setting. The game journal records the selected move's `depth`,
`score` and `score_is_lower_bound` alongside `completed_depth` and
`completed_score` for enabled players. The referee uses the completed score.
When no iteration finished, the completed score is null and the missing
score breaks the draw streak and that player's resignation streak.
