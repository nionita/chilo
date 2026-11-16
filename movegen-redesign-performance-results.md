# Chilo 0.8.0 move-generation redesign: performance results

Completed 2026-11-16 on `exp/movegen-state-redesign`. **The measured performance gate passes:** all four groups improved repeatably, with no detected search-equivalence differences. No merge, profile adoption or SPRT was performed.

## Aggregate results

Times below sum four passes of 1,000 roots per engine. Throughput is total nodes divided by total search time. Lower candidate/reference time ratios are better.

| Build | Profile | Reference seconds | Candidate seconds | Time saved | Throughput gain | Pass time-ratio range |
|---|---|---:|---:|---:|---:|---:|
| AVX2 | source defaults | 157.433 | 112.378 | 28.62% | 1.401× | 0.7028–0.7198 |
| AVX2 | search-01-logquiet | 117.624 | 83.657 | 28.88% | 1.406× | 0.7101–0.7135 |
| SCALAR | source defaults | 196.467 | 150.810 | 23.24% | 1.303× | 0.7556–0.7747 |
| SCALAR | search-01-logquiet | 144.506 | 109.586 | 24.17% | 1.319× | 0.7511–0.7624 |

## Equivalence and per-position results

All **32,000 measured searches** completed depth 7 and restored the position. Ordered legal/noisy move lists, total/completed nodes, score, best move, PV and all 87 captured search counters matched exactly within each profile, across all passes, both versions and both architectures. These are extensive practical checks, not a proof that every possible search tree is identical.

Each per-position ratio uses the candidate median divided by the reference median over four passes. **No root had a median-time regression in any group.** Individual noisy passes are retained in the archive.

| Group | Median ratio | Geometric mean | P10 | P90 | Largest ratio (least gain) | Reference roots below 1 ms |
|---|---:|---:|---:|---:|---:|---:|
| avx2-default | 0.7263 | 0.7351 | 0.6856 | 0.8083 | 0.9293 | 7 |
| avx2-logquiet | 0.7237 | 0.7308 | 0.6814 | 0.8043 | 0.9040 | 8 |
| scalar-default | 0.7809 | 0.7872 | 0.7356 | 0.8539 | 0.9231 | 3 |
| scalar-logquiet | 0.7740 | 0.7797 | 0.7326 | 0.8487 | 0.9547 | 5 |

The ten least-improved roots in each group, their FENs, timings and individual pass ratios are retained in `summary.json` (under the generic `worst_regressions` key; none actually regressed).

| Group | Opening time saved | Middlegame time saved | Endgame time saved |
|---|---:|---:|---:|
| avx2-default | 28.31% | 29.45% | 24.92% |
| avx2-logquiet | 28.32% | 29.72% | 26.33% |
| scalar-default | 23.15% | 23.88% | 20.05% |
| scalar-logquiet | 24.09% | 24.81% | 21.05% |

## Frozen method and limits

- Reference source: `89d62c589687dba7b41e71e080da1b0c53010dc2` (0.7.6). Candidate source: `6e4071d0e94fe51fd95618578fa6572ec4284f63` (0.8.0). Both extracted into isolated source directories and built with the same compiler and flags.
- CPU: Intel Xeon E3-1245 v5; one engine at a time pinned to logical CPU 2. Host idle before launch; powersave governor retained unchanged. No concurrent build or match during measurement. OS/background timing noise is reflected in pass variability.
- Corpus: shuffle the existing 2,000-root c07-bo1 development metadata with Python Random seed 20261116, take the first 1,000; next 12 roots are calibration only. Source hash verified against the original manifest. No held-out roots or optimizer labels were used. This is a historical c07 real-game distribution, not a universal chess workload.
- Composition: 170 opening roots (game ply <=20), 367 endgame roots (remaining roots with <=12 pieces), 463 middlegame roots. These labels are diagnostic, not sampling quotas.
- Net: frozen g4t4-64x8, SHA-256 `3ff2e4047e308f714e2f970fdd2146f71d26108a0491744c53b7f0417d7c1d0e` for every run. Source-default configuration therefore means source-default search parameters with this explicitly selected net.
- Working profile: log_quiet LMR, depth-1–5 futility margins [0,40,158,488,754], max depth 5, legacy NMP, RFP off. Source-default profile: legacy LMR, normal compiled futility defaults, legacy NMP, RFP off. TT has 1,048,576 entries on both sides.
- Calibration used only the reference AVX2 build at depths 7 and 8 on the 12 separate roots. Depth 7 was frozen for all measured roots/builds/profiles before candidate timing. No roots were dropped.
- Four whole-corpus passes per build/profile: A/B, B/A, A/B, B/A. Each process first performs an unmeasured depth-5 start-position warm-up. TT, heuristics and repetition state reset identically before every root.
- Benchmark harness includes the unmodified search.cpp translation unit to access untimed TT initialization. Engine code is not patched. The high-resolution steady-clock timer surrounds searchBestMove only; net/table loading, state reset, TT initialization, legality-list reporting and JSON output are excluded. This measures the engine search API, not UCI process startup. Native build flags: C++17, -O3, -DNDEBUG; AVX2 additionally -DCHILO_AVX2 -mavx2.
- Total measured-run wall time: 1,143 seconds (about 19 minutes), excluding preparation/calibration. Compiler version and all executable/input/harness hashes are in the receipt.
- Results establish a substantial CPU-specific depth-7 performance improvement on this corpus. They do not quantify Elo or establish every other experimental configuration, CPU or search depth. Preserve those distinctions during integration.

## Evidence and next step

[Evidence directory](experiments/evidence/movegen-perf-20261116/summary.json) contains the summary, contract, corpus, calibration, harness, build scripts/logs and raw compressed measurements, with SHA256SUMS. Executables, network and isolated source/build trees remain locally under `build/movegen-perf-20261116/`; their hashes are pinned in the contract.

To inspect raw data, unpack raw-measurements.tar.gz into the evidence directory; summarize.py regenerates summary.json. To reproduce the builds, extract the pinned source commits into reference/ and candidate/, build their scalar/AVX2 engine objects, then run compile_harness.py. Supply the exact pinned weights.bin. The driver verifies its contract and completed files; it refuses to overwrite partial jobs.

The next action is the separately authorized integration sequence in [the handoff](movegen-redesign-performance.md): merge into develop, propagate into active experiments, verify each experimental configuration, rebuild both sides for future comparisons, and select main separately. Existing frozen runs and historical evidence remain unchanged.
