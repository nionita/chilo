# Remaining-depth scaling for logarithmic quiet LMR

## Candidate

Use `develop` at `034b480` as the starting checkpoint, with the embedded
g4t4 network, the spsa150b futility margins, and PV-before. The variable
under test is the nominal reduction of an eligible quiet move.

Let `w` be the current zero-based quiet index and `d` the remaining depth at
the parent. Round once, after multiplying:

```text
R(w,d) = round(5.5 * ln(1 + w/25) * (1 + 0.40 * max(0, log2(d/8))))
```

The depth factor is 1 through depth 8, 1.40 at 16 and 1.80 at 32.
Multiplying keeps the depth effect proportional to move order and preserves
zero reduction at index zero. For example, moving from the initial
coefficient of 0.25 to 0.40 raises the nominal reduction from 5 to 6 at
`w=40, d=9`, from 6 to 7 at `w=48, d=10`, and from 5 to 6 at
`w=32, d=12`. Eligibility, the PV policy, clipping to a minimum child
depth of one, and the full-depth re-search condition use the existing rules.

The 60+1 Barbarossa PGN records a root-depth median of 14 for Chilo. During
Chilo's losses, 22.7% of its annotated moves completed at least root depth 16
and 13.4% completed at least root depth 17. An interior remaining depth of 16
first becomes available during root iteration 17.

The candidate precomputes its table once. Select it at build time with
`EXTRA_CPPFLAGS=-DCHILO_LMR_DEPTH_SCALING=1`. A plain build is the control.
The candidate identifies the setting in its LMR search diagnostics. The
setting applies to a whole executable, so a paired match would use separate
binaries. A per-player selector would be needed for a single-process
fixed-node match.

## Local checks for 0.25 and 0.40

The original 0.25 candidate is preserved at `7148fb2`.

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

The 0.40 build passed the state-validating engine and perft suites and both
search-entry suites. It matched the control and 0.25 builds exactly through
root depth 9 on the same eight positions. At the original node budgets it
kept the same eight root moves. It completed depth 13 in round 151, where
the control and 0.25 both completed depth 12. It kept the extra completed
ply seen with 0.25 in rounds 52 and 79. Its binary and paired results are in
`build/lmr-depth-scaling-040-20261123/`.

## Reproduction

From this topic checkout:

```bash
make BUILD_DIR=build/lmr-control build/lmr-control/release-avx2/chilo
make BUILD_DIR=build/lmr-depth EXTRA_CPPFLAGS=-DCHILO_LMR_DEPTH_SCALING=1 \
  build/lmr-depth/release-avx2/chilo
```
