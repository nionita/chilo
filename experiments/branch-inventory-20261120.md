# Chilo experiment branch inventory

Snapshot 2026-11-20 at `develop` `82fc3e1`. 114 local topic refs, of which 84 are Git ancestors of `develop` and 30 have commits outside it. `main` and `develop` are integration refs. The remote-tracking refs are listed below from the local repository.

**Test status** records located evidence. “Result not located” leaves the historical result open. **Adoption** records a working configuration or an engineering decision. **Merged** means the exact tip is an ancestor of `develop`, so superseded ancestors and planning pointers also count. A “No” can coexist with an equivalent implementation elsewhere.

For subsequent decisions, see the [queen-only QS closeout](qs-queen-only.md#cloud-closeout--2026-11-20),
the [DTZ+WDL adoption](syzygy-01-dtz-wdl-shared-tt4.md), and the
[UCI cleanup record](uci-cleanup-and-barbarossa-20261122.md). They record final
evidence and integration status after this snapshot.

## Recent experiment branches

| Branch | Tip | Test status | Adoption | Merged |
|---|---|---|---|---|
| `exp/adopt-pv-before-defaults` | `82fc3e1` | Exact g4t4 header verified. Plain build matched the pinned reference on 120 searches. Engine, UCI, match configuration, and perft checks passed. | Adopted and compiled as the default. | Yes |
| `exp/history-update` | `d780932` | Planning pointer. No unique implementation or match. | Open. | Yes |
| `exp/lmr-check-policy` | `d780932` | Planning pointer. No unique implementation or match. | Open. | Yes |
| `exp/lmr-policies` | `2ae3457` | PV-before won both fixed-node screens and timed H1 at 10+0.1, +17.50 ±5.80 Elo. PV-after and passed-rank protection variants are implemented and have no located strength result. | PV-before adopted. Other policies selectable. | Yes |
| `exp/movegen-state-redesign` | `f830a43` | Differential legality and restoration, perft, and matched performance passed. 1,000 measured roots. | Adopted as engine infrastructure. | Yes |
| `exp/nmp-profile-workflow` | `d7e5975` | Tuple validation, UCI qualification, and frozen runner checks. This branch adds preparation tooling. | Integrated tooling. | Yes |
| `exp/nmp-variation` | `a86c342` | Historical bootstrap capped at 52,000 games, +2.92 ±2.24 Elo, LLR +2.49. Runs on c07/RFP/legacy LMR. | Inconclusive. Legacy NMP retained. | Yes |
| `exp/qs-queen-only` | `123614c` | Correctness and resume checks passed. Latest available cloud interim: 2,892 games, −1.32 ±7.15 Elo, LLR −0.58. No terminal result located. | Selectable. All promotions remain the default. | Yes |
| `exp/rule50-eval-damping` | `abbe5c7` | Correctness and conversion replays. KBBK stayed 5/5 and KBNK stayed 1/5. | Unadopted. Park pending new evidence. | No |
| `exp/search-entry-order` | `2ca9942` | Release and validation search-entry tests, plus 60-game selfplay smoke matrix. Checks rule draws before search work and tracks QS repetition. | Correctness work for separate review. | No |
| `exp/search-estimates-skill` | `4bd115e` | Search-budget and match-duration estimation guidance. | Integrated tooling. | Yes |
| `exp/syzygy-dtz-root` | `9c4c0a1` | 3,358 endgame games versus TB off, +1.97 ±1.20 Elo. General-opening DTZ-off comparison absent. | Preferred DTZ candidate. Unadopted. | No |
| `exp/syzygy-dtz-transition-wdl` | `8f13af3` | 3,358 endgame games vs DTZ only: +0.31 ±0.97 Elo. 2,000 general-opening games: −33.81 ±11.44 Elo, cap inside SPRT bounds. | Park the original salted-TT fallback. | No |
| `exp/syzygy-dtz-wdl-dirty` | `0cc6a77` | 100 depth-12 middlegames matched DTZ-only exactly with zero WDL probes. Real-table fixtures still cut. No match record located. | Unadopted. Strength comparison open. | No |
| `exp/syzygy-wdl` | `6742849` | General-opening SPRT stopped after 118 games. Endgame match of 3,358 games: −4.45 ±1.60 Elo versus TB off. | Unadopted. Park as a playing policy. | No |
| `exp/syzygy-wdl-eval` | `fd2d738` | Correctness and 200-position replay. Capped adjustment: -1.35 +/- 1.33 Elo in 3,358 prepared endgame games. | Unadopted. Park this cap. | No |
| `exp/syzygy-wdl-root-filter` | `863b163` | 127 root labels matched independent checks. Root filtering plus interior WDL still reproduced the long choice in round 1257. | Unadopted. Root-only NNUE and DTZ explored separately. | No |
| `exp/syzygy-wdl-tree-filter` | `6343a4f` | Tree filter was 4.18× root-only search time in the 31-position replay. Root-only filter with ordinary TT scored +1.55 ±1.16 Elo at the endgame cap, LLR +0.82. | Unadopted. Park tree filtering. Root NNUE remains a comparison reference. | No |
| `exp/wdl-nnue-sibling-tiebreak` | `e39bc83` | 30 targeted 480k-node replays. Internal replacements changed no root move, score, PV, or completed depth. | Park. | No |

## Earlier experiment and tooling branches

| Branch | Tip | Test status | Adoption | Merged |
|---|---|---|---|---|
| `acc` | `d4890fc` | Use full rebuild eval in sparse positions. Separate performance result not located. | Integrated engineering history. See current source for later refinements. | Yes |
| `avx2` | `3e8a7c0` | Add AVX2 NNUE accumulator build. Separate performance result not located. | Integrated engineering history. See current source for later refinements. | Yes |
| `benchmark-progress` | `d39a959` | Show benchmark progress. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `c07-r75d6-gui` | `197cc8e` | Shares the configurable RFP source tip with rfp-150-d3. The historical 75/6 vs 100/6 fixed-node screen was cap-inconclusive. | Unadopted. RFP remains off. | Yes |
| `chilo-project-skills` | `a04bc85` | Record corrected futility gate results. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `codo` | `d208c8c` | Use per-ply NNUE accumulator frames. Separate performance result not located. | Integrated engineering history. See current source for later refinements. | Yes |
| `col` | `2504805` | Reduce selfplay collection overhead. Separate performance result not located. | Integrated engineering history. See current source for later refinements. | Yes |
| `consolidate-docs` | `14d6327` | Consolidate engine decision records. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `cuda` | `dcda375` | Fix NNUE trainer workers on Windows. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `dyn` | `bf588d1` | Add runtime NNUE weight loading. Separate performance result not located. | Integrated engineering history. See current source for later refinements. | Yes |
| `eman` | `8ec3c10` | Tighten futility and LMR reductions. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `engine` | `14a239e` | Rename engine tests and fix mate score reporting. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `eval` | `2a61fce` | Upgrade evaluation and bump version. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `fci` | `1c51825` | Improve fastchess wrapper config defaults. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `fix-futility-validation-shards` | `fac3e77` | Fix mate rescue root score consistency. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `fude1` | `1374cf8` | Historical in-check futility work. The 80-cp follow-up had historical SPRT acceptance. | In-check futility code integrated. The old 80-cp tuple is superseded. | Yes |
| `fude1-100` | `4c55788` | Alternative depth-one margin. No standalone acceptance located. | Unadopted. | No |
| `fude1-80` | `5d91462` | Historical 80-cp in-check futility setting accepted in a historical SPRT, per engine-decisions.md. | Historically accepted. Superseded by current spsa150b. | No |
| `futility-bo-pilot` | `db06e5a` | Offline/pilot BO and validation evidence. No separate accepted default from the pilot. | Tooling and evidence integrated. | Yes |
| `futility-continuous-loop` | `d2a41d7` | Consolidates futility SPRT evidence. Historical f01/f21/spsa150b progression recorded. | Workflow integrated. spsa150b is the current adopted tuple. | Yes |
| `futility-gated-hillclimb` | `ac02892` | Document reference-gated futility calibration. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `futility-margin-optimization` | `98ab369` | Document post-anchor mate rescue design. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `futility-mate-rescue` | `bc78495` | Add futility risk analysis diagnostics. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `futility-pareto-v4` | `10b8079` | f21 and SPSA-150B full evaluations are recorded. | Historical selection work. spsa150b is the current adopted tuple. | Yes |
| `futility-passed-pawn-guards` | `7e131e9` | Simplify seventh-rank futility move guard. Separate test result not located. | No adoption located. | No |
| `futility-passed-pawn-guards-control-margins` | `0bce71c` | Set pp7c to control futility margins. Separate test result not located. | No adoption located. | No |
| `futility-passed-pawn-move-guard` | `6a466c4` | Limit passed-pawn futility guard to advances. Separate test result not located. | No adoption located. | No |
| `futility-passed-pawn-move-guard-m100` | `da46fd0` | Add pp7e depth-one margin variant. Separate test result not located. | No adoption located. | No |
| `futility-per-root-reference` | `c8c6473` | Document per-root futility anchor status. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `futility-probe-cache` | `b105eb0` | Add content-addressed futility probe cache. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `futility-reuse-initial-evaluation` | `296bbcc` | Make campaign seed contracts path-independent. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `futility-score-regret` | `c4ba31f` | Add post-anchor mate rescue tooling. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `futility-site-collection` | `abf99d6` | Consolidated futility outcome evidence and site-collection tooling. spsa150b accepted H1 at longer control. c07 cap-inconclusive and framework-confounded. | Tooling integrated. spsa150b adopted. | Yes |
| `futility-spsa-optimizer` | `51cd44b` | Add SPSA futility margin optimizer. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `futility-static-eval-guard` | `c8316de` | Guard futility outside static score window. Separate test result not located. | No adoption located. | No |
| `futility-validation-batch` | `746c81c` | Add resumable futility campaign runner. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `futility-validation-shards` | `6abf853` | Add resumable futility validation shards. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `gated-dynamic-nmp` | `5d83d22` | Historical gate sweep. A later scoped port was qualified for timed experiments. | No adopted NMP variant. Later implementation is compile-time selectable in develop. | No |
| `go-nodes` | `cbcc27e` | Add fixed-node futility probe. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `history-saturating` | `fc21ef9` | Alternative quiet-history update. No independent strength result located. | Open. Evaluate on the adopted search profile. | No |
| `init_diag` | `8be0c63` | Add NNUE random sweep init presets. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `killer-after-captures` | `8e5f89a` | Move good captures before killers. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `l1t3` | `35aecf6` | Training 10m. Separate test result not located. | No adoption located. | No |
| `l1t3q2` | `883d862` | Higher quantisation. Separate test result not located. | No adoption located. | No |
| `l1t4` | `4d0f973` | Another training 8m. Separate test result not located. | No adoption located. | No |
| `lala` | `c2c5c3a` | Experiment per-lane lazy NNUE updates. Separate test result not located. | No adoption located. | No |
| `lazy-qs-see` | `aa58914` | Delay QS SEE filtering until move search. Separate performance result not located. | Integrated engineering history. See current source for later refinements. | Yes |
| `lmr-log-quiet` | `80af48b` | Cloud fixed-node H1 against legacy LMR. | Adopted first in search-01 and retained in search-02. | Yes |
| `lmr-sf-like-depth-check` | `d20638f` | Historical depth screen with a different reduction schedule and quiet counter. | Unadopted. Log-quiet became the selected schedule. | No |
| `minor-equal` | `a799c48` | Set minor equal version to 0.6.11. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `move-order` | `96e79fb` | Recorded fixed-depth benchmark with 25,783 FENs and ordA–D comparison. | ordB adopted in version 0.7.6. | Yes |
| `move-order-orda` | `5ed0628` | D7 +0.0199% and D8 +0.0196% nodes vs then-current order. | Unadopted. | No |
| `move-order-ordb` | `9522504` | D7 −0.00194% and D8 −0.00441% nodes, lowest in the fixed-depth comparison. | Adopted in version 0.7.6 on node evidence. | Yes |
| `move-order-ordc` | `d6caacd` | D7 +1.05% and D8 +0.46% nodes vs then-current order. | Unadopted. | No |
| `move-order-ordd` | `7960688` | D8 −0.00278% nodes vs then-current order. Slightly behind ordB. | Unadopted. | No |
| `mvvlva` | `efd73b6` | Wait for fixed-depth benchmark completion. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `mvvlva-corr` | `f6b384e` | Tune SEE piece values. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `nmp-fixed-depth-bo` | `4d0950a` | Gate and fixed-depth BO, held-out ranking reversal, then historical bootstrap timed SPRT capped inconclusive. | Search variant unadopted. Evidence and workflow retained. | Yes |
| `nnue` | `3a8fb10` | Move build outputs under build. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `nnue-v3` | `14d6327` | Consolidate engine decision records. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `nnue-v3-aligned-nnue` | `0f8b27a` | Align NNUE runtime data for faster inference. Separate performance result not located. | Integrated engineering history. See current source for later refinements. | Yes |
| `nnue-v3-avx2-activation` | `80f3689` | Vectorize NNUE activation. Separate performance result not located. | Integrated engineering history. See current source for later refinements. | Yes |
| `nnue-v3-byte-dense` | `a4e48e2` | Add byte-dense NNUE inference. Separate performance result not located. | Integrated engineering history. See current source for later refinements. | Yes |
| `nnue-v3-byte-dense-winbench` | `8ebcf80` | Windows benchmark target branch. No separate result audited. | Historical tooling branch. | No |
| `nnue-v3-byte-shift` | `fb6537e` | Add Windows NNUE benchmark target. Separate performance result not located. | Integrated engineering history. See current source for later refinements. | Yes |
| `nnue-v3-default-g3hl2q2` | `bd2e84d` | Historical default promotion. No independent match attribution in this audit. | Former embedded default. Superseded by g4t4. | Yes |
| `nnue-v3-dense-kernel` | `0775548` | Work around Windows UCI search thread race. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `nnue-v3-nnue-frame-copy` | `95f3504` | Reduce NNUE accumulator frame copy overhead. Separate performance result not located. | Integrated engineering history. See current source for later refinements. | Yes |
| `nnue-v3-qat` | `aa6cdf9` | Report QAT-aware NNUE export drift. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `nnue-v3-scale-sweep` | `7de9e7e` | Scale sweep tool and training lineage. No adopted setting attributable to this branch tip. | Historical tooling branch. | No |
| `nnue2` | `c3a8c03` | Refactor NNUE to two accumulators. Separate performance result not located. | Integrated engineering history. See current source for later refinements. | Yes |
| `noco5` | `8d4e34b` | Skip NNUE frames in low-piece subtrees. Separate performance result not located. | Integrated engineering history. See current source for later refinements. | Yes |
| `node-stats` | `08c249b` | Add null move instrumentation. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `null-depth2` | `dfccd21` | Try null move pruning from depth two. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `null-r3-r4` | `3006e09` | Try deeper null move reductions. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `perf` | `48b3c54` | Split stable engine code into private headers. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `persp` | `396405a` | Add scaled NNUE quantization. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `prof` | `49c5afe` | Optimize NNUE delta updates. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `pst` | `6aeea7f` | Add SEE-based capture ordering. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `qs-queen-promotions` | `a6b1839` | Older non-check QS version. Roughly 0.05% fewer nodes on 1,000 opening roots, with slightly worse elapsed time. | Rejected historically. Current queen-only QS is a separate implementation. | No |
| `resume` | `6bfb0b4` | Improve NNUE training runtime defaults. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `rfp-150-d3` | `197cc8e` | Historical fixed-node RFP 150/3 vs off: +13.90 ±9.61 Elo, LLR +0.843 at cap. | Inconclusive. RFP remains off. | Yes |
| `rfp-tt-nonlinear` | `c32409a` | Nonlinear variants built for GUI inspection. Linear RFP screens were cap-inconclusive. | Unadopted. RFP remains off. | Yes |
| `see-fast-nonnegative` | `e3aacbe` | Fast-path non-negative SEE checks. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `sefi` | `4b7b2b9` | Filter low-piece selfplay samples. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `seimp` | `e1464ef` | Improve main search and bump version. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `selfplay-bo-repeat-limits` | `abf99d6` | Same consolidated tip as futility-site-collection. Repeat-policy tooling and evidence handoff. | Integrated tooling. | Yes |
| `selfplay-futility-sprt` | `2679f49` | Add in-process fixed-node selfplay matches. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `selfplay-net-and-fifty-filter` | `d162d7a` | Ignore Codex marker file. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `selfplay-sprt-bo` | `3011d88` | Add resumable match-based futility Bayesian optimization. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `seno` | `af71905` | Add seeded-noise NNUE initialization. Separate test result not located. | Historical lineage. Standalone adoption not established. | Yes |
| `sprt` | `0f4678e` | Add fastchess concurrency overrides. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `tebo` | `f757abb` | Add TensorBoard NNUE training diagnostics. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `train1` | `6c92731` | Add NNUE training workflow wrapper. Separate test result not located. | Integrated tooling/evidence. | Yes |
| `tune-futility-tool` | `19612a7` | Add futility variant builder. Separate test result not located. | Integrated tooling/evidence. | Yes |

## Remote-tracking refs

| Ref | Local snapshot | Merged into develop |
|---|---|---|
| `origin/futility-bo-pilot` | `2679f49` | Yes |
| `origin/futility-score-regret` | `c4ba31f` | Yes |
| `origin/futility-site-collection` | `abf99d6` | Yes |
| `origin/main` | `d39a959` | Yes |
| `origin/nnue` | `de2be1e` | Yes |
| `origin/nnue-v3` | `14d6327` | Yes |
| `origin/nnue-v3-dense-kernel` | `0775548` | Yes |
| `origin/nnue-v3-qat` | `aa6cdf9` | Yes |

## Cleanup and follow-up

- **Options exposed on develop.** Keep PV-after for its planned comparison and retain the existing legacy and PV-exclude controls for reproducible comparisons. Keep queen-only QS available while the frozen cloud result is unresolved. Passed-rank protection is the next candidate for a test-or-retire decision.
- **Syzygy integration.** The DTZ, WDL, and damping policy branches are still outside develop. Preserve them as evidence and leave the parked policies out of the production option list. For integration, review the rule-draw/search-entry correction independently, then port the common table support and root DTZ in focused commits. Avoid bringing all predecessor options into develop through the DTZ branch history.
- **Next search comparison.** PV-after versus current PV-before on both otherwise identical engines. The candidate profile already exists. Resolve the old QS cloud screen before scheduling a new QS run.
- **Next tablebase comparison.** Root DTZ versus tablebases off on general openings, then shared-TT DTZ+WDL versus root DTZ if transition strength remains a priority. The shared-TT node result establishes no-probe parity and leaves timed strength open.
- **After those.** Quiet-history saturation is a distinct one-change experiment. Use a longer-control checkpoint periodically to assess the accumulated adopted settings.

## Evidence consulted

- Git refs and commit ancestry, and the current `develop` profile and source defaults.
- `develop:search-experiments.md`, `develop:lmr-log-quiet.md`, `develop:futility-tuning.md`, `develop:engine-decisions.md`, and `develop:experiments/nmp-parameter-followup.md`.
- Syzygy branch-local experiment notes and frozen logs in `build/dtz1-endgames-timed-20261119`, `build/dtz2-endgames-timed-20261119`, `build/dtz2-normal-sprt-overnight`, `build/wdl1-endgames-sprt-20261119`, and `build/wdl2-endgames-timed-20261119`.
- Queen-only cloud package and its last recorded interim. Live cloud status and any later result remain unverified.
