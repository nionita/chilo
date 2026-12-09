# Chilo Agent Notes

## Project Snapshot

`chilo` is now a small playable chess engine, not just a perft sandbox. The current tree includes:

- stable move generation and make/undo with perft regression coverage
- iterative-deepening alpha-beta search with TT, PVS, null move, LMR, futility, killer/history, and QS
- a tiny embedded NNUE-style evaluator
- a UCI binary
- self-play data collection
- a Python training/export pipeline for the NNUE weights

## What Matters

- `engine.h` is the public engine API. Start there.
- `chess.h` is only a compatibility umbrella include.
- `chess_position.h` and `chess_tables.h` are relatively stable low-level layers.
- Most engine work should happen in `.cpp` files behind `engine.h`.
- Perft correctness and full-state restoration are still the main safety rails. Do not treat search strength as a reason to weaken those checks.
- `engine-decisions.md` records non-obvious rationale, historical experiments,
  and rejected approaches; current source and current-state notes still win on
  any conflict.

## Search Development Workflow — 2026-11-14

- Read `search-experiments.md` before choosing a branch, baseline or search
  experiment. `develop` is the shared integration branch for engine code,
  tooling, diagnostics and selectable search implementations; `main` retains
  periodically selected release checkpoints. Neither branch name establishes
  playing strength. Preserve measured history and frozen artifacts. Commit
  experiment notes under `experiments/` on the topic branch. Record closeouts
  on `develop` and tag unique evidence before retiring a branch. See
  [experiment notes and branch closeout](search-experiments.md#experiment-notes-and-branch-closeout).
- Use short-lived `exp/<idea>` branches from current `develop`. Keep reusable
  tooling in focused commits where practical and integrate it into `develop`
  promptly. Reuse a relevant experiment branch for related follow-up work,
  bringing it up to current `develop` before implementation; verify and commit
  the work there, then merge it into `develop`. Update branches on demand,
  not after every integration; inactive branches need no synchronization. Do not
  maintain a separate permanent tools branch or replace whole search files
  from historical branches. Do not rewrite published or measured history.
- Correctness-checked implementations may enter `develop` as selectable options
  before timed acceptance. Code availability, a selected experimental profile,
  and time-control-specific strength evidence are separate things. Perft and
  full-state restoration checks remain required for relevant engine changes.
- The operator adopted `search-08-lmr-depth` on 2026-12-09. Ordinary builds use
  LMR depth scaling with coefficient 0.40 and anchor 5. Named profiles and
  fixed-node match configs retain scaling off when the field is omitted.
  See the [LMR adoption record](experiments/lmr-depth-scaling.md#adoption).
  The profile inherits `search-07-pve`, adopted on 2026-12-05, and its shared
  piece table `185 / 760 / 760 / 1010 / 1497` for pawn, knight, bishop, rook
  and queen. See the [piece-value closeout](experiments/nnue-piece-values.md#adoption).
  Named preparations resolve omitted piece values to the classic table.
  The profile inherits `search-06-qs-delta500`, adopted on 2026-12-04. It adds
  calibrated +500 quiescence delta pruning to `search-05-partial-root`,
  retaining checking captures, promotions and check evasions.
  See [the delta adoption record](experiments/qs-delta500-adoption.md).
  Ordinary UCI builds from `develop` enable `PartialRootResult`
  and offer `SearchTrace`, off by default. Named timed profiles select their
  partial-root policy explicitly. Direct search API callers opt in, and cloud
  selfplay uses completed iterations. See the [partial-root adoption](experiments/partial-root-result.md#adoption).
  The baseline inherits `search-04-see-checks`, which extends checks below the root
  when the move's SEE is non-negative. This is the sole check extension
  policy. The profile inherits frontier QS checks, logarithmic quiet LMR
  with `subtract_one_before_clip` at PV nodes, passed-pawn protection,
  spsa150b `[0,40,158,488,754]` at depths 1–5, legacy NMP, RFP off, all QS
  promotions and the frozen g4t4 net. Frontier QS checks are selectable via
  `QSFrontierChecks` or `--no-qs-frontier-checks`. New match profiles record
  `check_extension_policy: nonnegative_see`. Use original frozen binaries
  and runners for historical checking policies. See
  [the adoption record](experiments/uncapped-check-extensions-see.md#adoption).
- For tablebase-enabled play, the operator adopted four-piece root DTZ plus
  interior WDL fallback with shared TT keys on 2026-11-21. The
  [adoption record](experiments/syzygy-01-dtz-wdl-shared-tt4.md) pins the
  tested checkpoint, settings and match evidence. In `develop`, set
  `SyzygyPath` to enable the adopted policy. The default limit is four.
  An empty path or limit zero disables tablebases. Verify the specific build
  before setting UCI options. Runtime `Hash` and retired policy removal are
  recorded in [the UCI cleanup and Barbarossa notes](experiments/uci-cleanup-and-barbarossa-20261122.md).
- Branches and tags identify source, not all behaviour. Pin the profile and
  its hash, source commit, build flags, executable/net/book hashes and match
  settings in each run receipt. Baseline tags are immutable; an update gets a
  new profile ID/tag. The two initial baseline tags intentionally identify the
  same source, with different named profiles. Record the effective settings
  even when a new experiment uses the current defaults.
- `scripts/prepare_search_match.py` materializes supported profiles from the
  current clean committed checkout into isolated Linux AVX2 engines, frozen
  inputs/runners, runnable configs and a hash receipt. The profile source ref
  records provenance; minimum implementation commits must be ancestors. Use
  the prepared `launch.py` for verification, start and resume. Preparation and
  dry runs never authorize matches. See `search-experiments.md` for commands.
  Initial tagged profile files retain their historical pending-support notes;
  current workflow notes describe the implemented support.
- Timed profile preparation supports the existing gated/dynamic NMP shape with
  explicit `nmp_parameters`: `eval_offset`, `eval_depth_multiplier`, and
  `reduction_base`. The beta floor -2000 and divisors 4/512 are fixed; no new
  shapes are supported. Distinct tuples build separate engines, qualified through
  compiled UCI diagnostics and NMP counters. Cloud selfplay preparation rejects
  gated NMP because it has no per-player NMP selection. See
  `experiments/nmp-parameter-followup.md`; the historical SPRT finished
  game-cap inconclusive at 52,000 games and remains frozen.
- The engine uses logarithmic quiet LMR, protects every passed pawn move,
  and searches all promotions in quiescence. The first ordered legal move
  and root remain unreduced. PV nodes use `subtract_one_before_clip`.
  New profiles must declare that policy. Selfplay match JSON may omit the
  field and the effective settings still record PV-before. Historical
  alternatives require their original executables and runners. UCI `Hash`
  sets the TT size at runtime in MiB, with default 24 and range 1–1024.
  See `lmr-log-quiet.md` for the PV-before adoption and PV-after result.
- Both fixed-depth tools accept explicit per-engine UCI options and share
  `scripts/fixed_depth_common.py`; freeze that module with either runner.
  `benchmark_fixed_depth.py` uses repeatable `--baseline-option` and
  `--candidate-option NAME=VALUE`. The node matrix uses per-candidate `options`,
  1–4 workers, strict v2 recovery contracts and completed-depth checks. Old
  contractless checkpoints require their original runner. See the fixed-depth
  section of `search-experiments.md`; no automatic corpus or match launch.
- Combine selectable ideas through explicit profiles. Where interactions matter,
  compare B, B+A, B+C and B+A+C; do not add individual Elo estimates or reuse
  another framework/profile's labels without compatibility checks. Rebuild both
  sides on the same framework for a fresh comparison; preserve old binaries.
- New cloud fixed-node screens use normalized SPRT [0,5]; local timed SPRTs use
  [0,2], alpha/beta .05 unless explicitly changed. Periodically freeze combined
  checkpoints and assess accumulated progress at longer time controls, using
  SPRT or a predeclared fixed-length timed match. Report evidence by control
  and budget; short-control acceptance does not establish long-control safety.
- Keep new local fixed-game fastchess runs in `~/fastchess/matches` and
  local fastchess SPRTs in `~/fastchess/sprt-runs`. Give each run a dedicated
  directory with its frozen inputs, receipt, log, PGN and resume state.
  Existing runs recover from their original paths.
- Source/tool integration and profile adoption never modify an existing run's
  fingerprints, settings or artifacts. Check compatibility at safe boundaries;
  retain exact old executables/runners for recovery. Preparing branches, profiles
  or packages does not authorize starting matches, cloud work or cron jobs.

## Current Layout

```text
/home/nicu/Sources/chilo/
├── engine.h
├── chess.h
├── chess_position.h
├── chess_tables.h
├── attack.cpp
├── movegen.cpp
├── make_unmake.cpp
├── perft_lib.cpp
├── eval.cpp
├── search.cpp
├── chilo.cpp
├── selfplay_collect.cpp
├── eval_fen.cpp
├── futility_probe.cpp
├── perft.cpp
├── perft_diag.cpp
├── engine_tests.cpp
├── generated/
│   ├── generated_nnue_weights.h
│   └── generated_nnue_manifest.json
├── build/
│   ├── release/
│   ├── release-avx2/
│   ├── debug/
│   ├── validate/
│   ├── win64/
│   └── win64-avx2/
├── scripts/
│   ├── benchmark_fixed_depth.py
│   ├── build_futility_variants.py
│   ├── dedup_training_csv.py
│   ├── fastchess_sprt_config.example.json
│   ├── nnue_contract.json
│   ├── nnue_common.py
│   ├── prepare_nnue_dataset.py
│   ├── run_fastchess_sprt.py
│   ├── run_nnue_workflow.py
│   ├── test_build_futility_variants.py
│   ├── test_nnue_pipeline.py
│   ├── test_tune_futility.py
│   ├── tune_futility.py
│   ├── train_nnue.py
│   ├── export_nnue.py
│   ├── verify_nnue_workflow.py
│   └── setup_python_env.sh
├── requirements-nnue.txt
└── Makefile
```

## Important Specifics

- NMP fixed-depth efficiency work is scoped in `nmp-fixed-depth.md`. The
  `nmp-fixed-depth-bo` branch retains all recent BO tools and selectively ports
  historical gated/dynamic NMP behind `CHILO_NMP_GATED_DYNAMIC=1`; normal NMP
  remains legacy. The frozen c07/linear-RFP-100-depth-6/g4t4 control and receipt
  live under `~/Tune/Engines` and `~/Tune/nmp/artifacts`. Never rebuild the
  frozen control in place, mix historical regret/game-outcome labels into the
  node-sum objective, or silently discard incomplete/deep-expensive positions.
  The approved staged pilot uses 100 development/100 held-out non-mate-scored
  roots from completed c07 games and depths 10/12/14, with a gate sweep before
  BO. See `scripts/sample_nmp_roots.py` and `scripts/run_nmp_depth_pilot.py`.
  Preparing a package does not authorize launching cloud work.
  `run_nmp_bo.py` adds sequential 3-parameter BO over 2k roots/depth 12, with
  24 space-filling bootstrap points before BO, compiled tuple artifacts,
  per-position fsynced resume, strict runtime/measurement fingerprints and STOP.
  `package_nmp_bo.py` prepares its minimal cloud package; do not import 100-root
  pilot labels as if they were observations of the new 2k objective.

- Futility optimization is paused as of 2026-10-27; read the closing assessment
  at the top of `futility-tuning.md` before resuming historical plans. The
  SPRT-accepted best remains spsa150b `[0,40,158,488,754]`. Timed c07 ended
  game-cap inconclusive at +2.75 +/- 2.27 Elo, with a different engine framework
  from its opponent; l06/l08 are parked, not rejected. No automatic base/default
  changes or new tuning runs follow from those results. Review prior LMR/history
  experiments before selecting the next independently scoped search change.
- The evaluator is no longer the old handcrafted tapered eval. `eval.cpp` runs inference only. The compiled engine has a built-in fallback net from `generated/generated_nnue_weights.h`, but it can also load a runtime `.bin` weights artifact with a different hidden size.
- Search now uses per-ply NNUE accumulator frames. Each searched child starts from a capacity-reused copy of the parent accumulator and applies its move delta once, so returning from the child does not need NNUE undo work. Low-piece children at or below `NNUE_REBUILD_PIECE_THRESHOLD` skip accumulator-frame preparation entirely and reuse rebuild eval for the whole subtree. `evaluate(pos)` remains the full-rebuild reference path for tools and tests, and `performance.md` contains the branch-local before/after profiling for these changes.
- The training/export contract is explicit. Keep `eval.cpp`, `generated/generated_nnue_weights.h`, `generated/generated_nnue_manifest.json`, and `scripts/nnue_contract.json` in sync.
- Integer export is scale-driven now. `scripts/export_nnue.py` writes input, hidden, and output quantization scales plus hidden sizes into the generated manifest/header or runtime `.bin`, and `eval.cpp` must use the same shift-based clipped math as the Python parity path.
- The Tiny NNUE stores white/black perspective accumulators and feeds them to dense inference as active/passive (side to move / opponent); raw board pieces are remapped to relative friendly/enemy planes at inference/training time.
- `eval_fen.cpp` exists mainly for Python-to-C++ NNUE parity checks.
- Fixed-node search preserves the last fully completed iterative-deepening result. `SearchResult.nodes` and diagnostics include interrupted-iteration work; `completedNodes`, depth, score, best move, and PV do not. `futility_probe.cpp` uses this contract with isolated TT state to emit per-position JSON Lines for external margin-tuple analysis.
- `scripts/tune_futility.py` expands explicit, linear, and power margin candidates, fingerprints separate anchor/candidate phases for resume, and ranks by mean normalized reference-root score regret (P90, median and tuple break ties). Current anchors use `per_root_v1`: equal node caps per root move and a target depth above the frozen baseline. Never pool these with legacy shared-budget references. Move agreement and depth are diagnostics; timed match evidence is recorded separately by time control.
- `scripts/run_futility_loop.py` drives resumable, cron-safe development/pooled-validation phases and a manually managed SPRT queue. `search.backend` defaults to `pareto`; `bo` uses the sibling tinibo library to optimize SR4 mean regret, with separate unchanged development/validation selectors. BO requires one worker, compatible measured labels, pinned numerical code/runtime and phase-boundary reconfiguration; it never learns from validation/Elo labels or automatically promotes the base. See `scripts/futility_loop_bo.example.json` and the maintained BO sections in `futility-tuning.md` before preparing a run.
- Futility data lives under `~/Tune/futility/validation/`; its `README.md` describes the canonical populations and retained evidence. Development is G3-SR4 (22,825 trusted positions); pooled selection is eight shards totaling 141,099 trusted positions. `futility-tuning.md` records the tinibo handover procedure, BO evidence, scaling estimates and refitting compatibility rules. Engine changes can invalidate historical targets even when the margin tuple is unchanged.
- `scripts/build_futility_variants.py` materializes selected futility tuples as isolated, short-code AVX2 UCI binaries from a `chilo.futility_variants.v1` manifest. It uses compile-time defaults only for those binaries, keeps the normal source defaults unchanged, and does not copy NNUE nets; pass shared test weights through the fastchess wrapper.
- `selfplay_collect.cpp` is the training-data collector. It records evaluated leaf positions, skips noisy leaves that are terminal or in check, prints progress/ETA during long runs, and only requests exact all-root scores during the opening stochastic sampling window; later plies use normal root PVS plus best-move leaf retention.
- `selfplay_collect.cpp` refuses to overwrite existing output/debug-output files. If `--seed` is not provided, it derives a seed from time and process id and prints it so runs can be reproduced later.
- `selfplay_collect --match-config CONFIG --run-dir DIR [--resume]` is a separate, single-worker competitive mode. Two caller-owned `SearchContext`s isolate TT/heuristics/history, preserve between-move TT reuse and reset per game. Match mode uses one shared explicit net, runtime futility arrays, fixed nodes per move, a separate threefold/terminal referee, paired openings, and normalized pentanomial SPRT compatible with fastchess `072859b`. `games.jsonl` is the checksummed completed-game journal; statistics count complete pairs only. Keep default-context search and training collection behavior unchanged. See `scripts/selfplay_match.example.json`, `make selfplay-match-tests`, and the match-mode notes in `futility-tuning.md`. Per-game node allocation and concurrent matches remain future work.
- `scripts/run_selfplay_bo.py` is a standalone, sequential Linux game-outcome optimizer, not the regret BO loop. It uses tinibo **v4**, difference coordinates with actual-margin model/proposal bounds, `y=0.5-score` and paired-score mean variance, including capped inconclusive matches. Repeated tuples get independent fresh opening seeds and real matches; never use the proxy cache or mix regret labels. Bootstrap/resume require identical executable/net/book hashes, fixed base, nodes, SPRT and adjudication; pair caps may differ only when importing into a new optimizer run. Reserve proposals/RNG state before launch and commit observations/checkpoints together. Cron `run --resume` respects STOP; explicit `resume` clears it after validation. Preserve the frozen binary, full journals and numerical runtime for recovery. See `scripts/selfplay_bo.example.json`, `make selfplay-bo-tests`, and the game-outcome BO section of `futility-tuning.md`. Do not rebuild a frozen match binary and then expect historical observations to remain compatible.
- The dataset pipeline is sharded now. Do not assume one CSV in and one `samples.npy` out.
- Match-based BO's optional `repeat_policy` limits the fraction of new matches that repeat any previously measured tuple and their consecutive streak. Bootstrap observations do not consume this quota; all observations remain in the model. Omission preserves unrestricted repeats. `prepare_selfplay_bo_followup.py` verifies stopped-run journals and builds a fresh config carrying finished measurements and the remaining budget; never modify a frozen old checkpoint to bypass source fingerprints.
- `scripts/prepare_selfplay_bo.py collect` merges completed match evidence additively into a portable store (four verified match files per measurement ID); `prepare` builds a fresh config from that store and a machine-local template. Deduplicate measurements, not tuples; retain independent repeats, reject shared opening seeds and changed contracts. Collect on the cloud before transfer, then merge the copied store and local runs. `--path-map` handles relocated BO observation paths; artifact CLI overrides handle machine-local locations. No checkpoint restoration, engine rebuild, implicit game launch or remaining-budget subtraction. See README's reusable measurement collection section.
- Use the repo-owned `skills/chilo-selfplay-bo-preparation/SKILL.md` for additive match-evidence collection and fresh local/cloud BO preparation workflows; it covers portable stores, multi-source merging, model changes and 150-to-1,500-pair follow-ups without launching matches.
- `dedup_training_csv.py` is the scalable exact-row dedup step for raw collector CSVs. Keep dedup outside the trainer and preprocessor; do not collapse by FEN alone unless that policy changes explicitly.
- `prepare_nnue_dataset.py` takes many CSVs and writes a dataset directory with `manifest.json` plus shard `.npy` files. It accepts both normal headered collector CSVs and headerless `sort | uniq` outputs. Hidden size is not part of dataset preparation.
- `train_nnue.py` streams shards instead of loading one monolithic dataset, and hidden size is chosen there. The contract default hidden size is currently `64`.
- `export_nnue.py` validates against the sharded dataset manifest before generating the built-in C++ header and/or a runtime-loadable `.bin` weights file.
- Runtime `.bin` exports use the same feature contract but can have a different hidden size than the built-in fallback. Explicit `--weights` load failures are fatal; same-basename sidecar load failures fall back to built-in weights.
- `run_nnue_workflow.py` is the operator wrapper for dedup -> prepare -> train -> export, with optional temporary engine verification against the exported weights.
- `run_nnue_workflow.py` uses a pragmatic default export tolerance (`256`) so short real-data training runs can usually produce a first quantized export without extra flags.
- `run_fastchess_sprt.py` is the operator wrapper for two-engine fastchess SPRT tests. Keep fixed tournament settings in a JSON config and put each run in a dedicated directory with the standard `fastchess_state.json` autosave/resume file. It accepts `opening.format=fen` and materializes a normalized EPD book in the run directory, clamping invalid fullmove counters below `1` to avoid bogus fastchess PGN numbering. `--concurrency`, `--force-concurrency`, and `--no-force-concurrency` override config defaults for new wrapper runs. If `--config` is omitted, the wrapper falls back to `FASTCHESS_SPRT_CONFIG`. The config may define `engine_root`, `weights_root`, and a stable `engine_b` block; CLI engine/net overrides still win. `--resume-state /path/to/fastchess_state.json` recovers the full wrapper context from `fastchess_command.json`.
- The repo keeps a checked-in generated NNUE export so the engine builds without running Python first.
- C++ build outputs now live under `build/`, split by mode. Do not put new binaries or object-file targets back in the repo root.

## Experiment Continuation And Minimal Transfers

- Separate **measurement compatibility** from **optimizer replay**. Parameters
  that only govern future proposals (for example BO `kappa`, acquisition settings,
  proposal-pool settings or remaining step budget) do not invalidate previously
  measured observations. Design continuation tools to permit explicit, recorded
  changes to these settings at safe measurement boundaries, retaining completed
  measurements and their uncertainties. Refit when required; do not demand an
  identical optimizer checkpoint merely to reuse compatible data. Keep an
  already reserved/pending match's tuple, opening seed and match settings fixed.
  Engine/net/book, fixed opponent, search budget and outcome/adjudication changes
  require separate compatibility checks; they must not silently reuse old labels.
  Exact unchanged-run recovery still needs strict checkpoint/runtime validation.
  This is a design rule, not permission to hand-edit current fingerprinted runs
  before supported reconfiguration exists.
- Transfer **only data needed on the destination**. Reuse existing artifacts
  after content-hash verification instead of resending them. For BO bootstrap,
  export compact observations, uncertainties, IDs/seeds and compatibility metadata
  from the verified local evidence; do not send historical game journals merely
  to repeat verification remotely. Pin the export hash and check its contract and
  summary statistics. Hashes detect changes, not authenticity: use trusted exports
  and verify transfer hashes. Retain full originals in the backed-up canonical
  store, and retain new match journals where needed for recovery/collection.
  Prefer incremental transfers over duplicated stores when equally safe.

## Build And Test Shortcuts

- `make` builds release binaries.
- `make release-avx2` builds Linux release binaries with `-DCHILO_AVX2 -mavx2`; these require AVX2-capable CPUs.
- `make debug` builds debug binaries.
- `make validate` builds with expensive state-restoration checks.
- `make windows64` cross-builds Windows release binaries.
- `make windows64-avx2` cross-builds Windows release binaries with `-DCHILO_AVX2 -mavx2`; these require AVX2-capable CPUs.
- `make python-env` creates `.venv` and installs CPU-only PyTorch plus Python requirements.
- `make nnue-python-tests` runs the Python smoke tests, including the NNUE pipeline and fastchess wrapper tests.
- `make nnue-verify` runs preprocess -> train -> export -> rebuild -> C++/Python parity verification.
- Built artifacts land under `build/release`, `build/release-avx2`, `build/debug`, `build/validate`, `build/win64`, and `build/win64-avx2`.

## Environment Gotchas

- This workspace often fails basic shell commands inside the sandbox with `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted`. If that happens, rerun the command with escalation instead of wasting time debugging the command itself.
- The repo root may still contain stale legacy build outputs from older layouts. Prefer the files under `build/`.
- `.venv/` is local-only. Use it for the NNUE scripts; do not depend on system `torch`.
- `generated/generated_nnue_weights.h` is generated data for the built-in fallback net. Runtime `.bin` files can override it at startup via `--weights` or a same-basename sidecar.

## Likely Next Work

- improve the NNUE architecture and training targets
- add stronger UCI/options support
- continue search/eval tuning without breaking perft or undo-state guarantees
