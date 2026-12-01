# Adoption of the Barbarossa search corrections

On 2026-11-25 the operator adopted the QS stalemate fix, legal SEE
recaptures, checked QS evasions and the search repetition rule from
`exp/qs-stalemate` and `exp/repetition-scope`. The en passant hash
correction had already entered develop.

The operator also adopted the two checking policies from
`exp/frontier-checks`. The working baseline is
[`search-03-checking`](profiles/search-03-checking.json). At the first
out-of-check node in QS, legal checks are included alongside the usual
captures and promotions. The allowance survives initial forced evasions.
A checked node in regular search, including the horizon, can spend one
extension. The limit remains two extensions per line.

Both options default to true. UCI exposes `QSFrontierChecks` and
`CheckExtensions`. The equivalent CLI disable switches are
`--no-qs-frontier-checks` and `--no-check-extensions`. The startup enable
flags remain valid. API settings and per-player match profiles can choose
the options independently. Preparation resolves both options to false in
older named profiles that omit the fields. Direct selfplay runs record
the resolved settings in their contract.

The baseline retains PV-before logarithmic quiet LMR, spsa150b futility,
RFP off, legacy NMP and the g4t4 net. The historical combined experiment
included configurations with RFP enabled and with FP/RFP both disabled.
See the [closeout](barbarossa-search-closeout-20261125.md) for the
settings and results of each frozen run. The operator decision adopts the
defaults based on that body of evidence. The timed tests characterized
the effect of futility and RFP on the combined engine.

The correctness and API checks include release and state-validating
search entry tests, the engine regression suite, perft, UCI/profile
tests and fixed-node selfplay contract tests. Both checking settings on
and both off were checked against the archived `916a8b7` build on nine
positions through depth 6. Move, score, nodes and PV matched at every
completed iteration.

The replay and depth-2 tree branches retain their original trace builds
and reports in the evidence tags. The combined depth-2 and timed branches
retain their experiment history and the timed experiment's FP/RFP CLI.
The adopted source integrations are the three topic branches above.
