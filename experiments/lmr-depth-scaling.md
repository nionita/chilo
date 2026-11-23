# Remaining-depth scaling for logarithmic quiet LMR

## Candidate

Use `develop` at `034b480` as the starting checkpoint, with the embedded
g4t4 network, the spsa150b futility margins, and PV-before. The variable
under test is the nominal reduction of an eligible quiet move.

Let `w` be the current zero-based quiet index and `d` the remaining depth at
the parent. Round once, after multiplying:

```text
R(w,d) = round(5.5 * ln(1 + w/25) * (1 + 0.25 * max(0, log2(d/8))))
```

The depth factor is 1 through depth 8, 1.25 at 16 and 1.50 at 32. These
anchors give an initial scale for comparison. Multiplying keeps the depth
effect proportional to move order and preserves a zero reduction at index
zero. At depths 8, 16 and 32 the nominal reductions at quiet index 32 are
5, 6 and 7 plies. Eligibility, the PV policy, clipping to a minimum child
depth of one, and the full-depth re-search condition use the existing rules.

The candidate precomputes its table once. Select it at build time with
`EXTRA_CPPFLAGS=-DCHILO_LMR_DEPTH_SCALING=1`. A plain build is the control.
The candidate identifies the setting in its LMR search diagnostics. The
setting applies to a whole executable, so a paired match would use separate
binaries. A per-player selector would be needed for a single-process
fixed-node match.

## Local checks

The control engine suite, candidate state-validating engine suite, and
candidate release and state-validating search-entry suites passed. The LMR
tests cover all quiet indices, remaining depths 3–64, and the existing PV
policies. State-validating perft returned 197,281 nodes at depth 4 from the
starting position and 97,862 at depth 3 from Kiwipete.

Eight targeted Barbarossa positions matched exactly through root depth 9.
The first child at that root depth has remaining depth 8, so the new table
is inactive throughout. Completions, PVs, scores, nodes, and deterministic
counters matched. The cold fixed-node repeat used the original PGN
node counts and reconstructed the full game history. Both AVX2 builds
used the embedded g4t4, 64 MiB Hash and four-piece Syzygy. The candidate
reached one additional completed ply in rounds 52 and 79, and the root
choice stayed the same in all eight positions. These targeted replays
establish activation and describe changes in search work. Playing strength
is still unmeasured.

The binaries and raw comparisons are in
`build/lmr-depth-scaling-20261123/` in the main workspace. The
`diagnostic.json` file pins their hashes, the position source, settings,
and individual measurements.

## Reproduction

From this topic checkout:

```bash
make BUILD_DIR=build/lmr-control build/lmr-control/release-avx2/chilo
make BUILD_DIR=build/lmr-depth EXTRA_CPPFLAGS=-DCHILO_LMR_DEPTH_SCALING=1 \
  build/lmr-depth/release-avx2/chilo
```
