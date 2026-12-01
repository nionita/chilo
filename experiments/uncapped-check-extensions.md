# Uncapped check extensions below the root

## Comparison

The control is `develop` at `da9536ee5a225eb1d04b1720deb1a4f603931b81` with
[search-03-checking](profiles/search-03-checking.json) (profile SHA-256
`a552ada2d19ad4fd4cf7e3bf675fa4fb8fd58fa63f4cc522fc72685b7b72f6a1`).
Use the same profile settings and frozen g4t4 net for both builds, with
`CheckExtensions` enabled. The control can extend at the root and spends up
to two extensions along a line. The experiment applies extensions only
below the root, with the existing stack bound as the sole extension limit.

A checked alpha-beta node adds one to its depth before deciding whether to
enter quiescence or probe the TT. The normal child-depth decrement then
consumes that ply. The TT uses the effective depth and shares entries
across extension histories. Changing `CheckExtensions` clears the
affected search context's TT. Root TT stores use the nominal iteration depth.

## Evidence

- Release and state-validation search-entry and engine suites passed.
- A depth-one forced countercheck line extended three checked nodes below
  the root. A checked root used nominal depth. A seeded TT entry cut off at
  sufficient effective depth, and option changes invalidated earlier entries.
- State-validation perft returned 197281 for startpos at depth 4 and 97862
  for Kiwipete at depth 3.
- Strength and search cost remain unmeasured. The experiment is held on
  `exp/uncapped-check-extensions`.
