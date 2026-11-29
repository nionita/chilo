# Partial root results on search interruption

Status: Correctness verified. Playing strength is unmeasured.

## Comparison

The experiment uses the completed root moves from the deepest iteration reached when a deadline, node limit, or UCI stop interrupts search. Ordinary root ordering already puts the previous iteration's best move first. If that move has yet to finish, the search keeps its previous result. A challenger must finish any required full PVS re-search before it can take over.

The control is `search-03-checking` (`experiments/profiles/search-03-checking.json`, SHA-256 `a552ada2d19ad4fd4cf7e3bf675fa4fb8fd58fa63f4cc522fc72685b7b72f6a1`) on the `da9536e` framework plus the selectable change. For a matched comparison on one binary, set `PartialRootResult` to `false` for the control and `true` for the candidate. The option defaults to `true` in the UCI build on `exp/partial-root-result` and `false` on `develop`. Engine API callers select the mode through `SearchLimits::usePartialRootResult`.

A partial result reports the selected depth, score lower bound, and PV. `completedNodes` still ends at the last complete iteration, while `nodes` includes the interrupted work. The root TT exact store requires a complete iteration. Full-root score collection, training sample hooks, and futility-margin tracing retain their existing completion rules.

## Correctness checks

- The release and state-validation engine suites passed, including perft, position restoration, and the search-entry tests.
- Fixed-node tests use the position after `1. e4 c5` with the embedded net. At 104 nodes the previous depth survives. At 105 nodes the previous best has a depth-two score. At 415 nodes `d2d4` is still in its full re-search and `d2d3` is selected. At 435 nodes `d2d4` is accepted. With the option off, the 435-node search returns the depth-one result. Both settings agree when depth two completes.
- UCI checks covered the default, both explicit settings, `go movetime`, game clocks, and asynchronous `stop`. When a partial result was published, the final `lowerbound` PV began with the announced `bestmove`.
