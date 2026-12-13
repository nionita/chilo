# Chilo

Small chess engine project with:

- a perft driver and diagnostics for move-generation validation
- a tiny embedded NNUE evaluator and alpha-beta search
- a basic UCI engine binary for GUI integration
- a self-play training-data collector
- a Python NNUE training/export pipeline

## Search development

Use [search-experiments.md](search-experiments.md) for the shared `develop`
branch, short-lived `exp/*` topics, immutable baseline tags and explicit search
profiles. Ordinary UCI builds from `develop` use `search-08-lmr-depth` with
partial-root results, non-negative-SEE check extensions below the root, frontier
QS checks, embedded g4t4, PV-before log-quiet LMR with 0.40 / 5 depth scaling,
spsa150b futility, legacy NMP, RFP off, calibrated +500 quiescence delta pruning, and the shared
piece table `185 / 760 / 760 / 1010 / 1497`. `SearchTrace` is
available and defaults to off.
Agent rules are in `AGENTS.md`.

## Files

- `engine.h`: public engine API
- `chess.h`: compatibility umbrella include
- `chess_position.h`, `chess_tables.h`: position/types layer and precomputed attack tables
- `attack.cpp`, `movegen.cpp`, `make_unmake.cpp`, `perft_lib.cpp`: move-generation and perft core
- `eval.cpp`: NNUE static evaluation, generated fallback weights, and runtime weight loading
- `search.cpp`: iterative-deepening alpha-beta search
- `chilo.cpp`: UCI engine binary entry point
- `selfplay_collect.cpp`: self-play training-data collector
- `eval_fen.cpp`: tiny CLI for evaluating one or more FENs with the compiled engine
- `nnue_eval_bench.cpp`: rebuilt/incremental NNUE evaluation throughput benchmark
- `futility_probe.cpp`: fixed-node futility-margin probe with JSON Lines output
- `futility-tuning.md`: persistent futility-filter and SPRT decision log
- `perft.cpp`: CLI entry point for running perft
- `perft_diag.cpp`: subtree divide helper for isolating perft mismatches
- `engine_tests.cpp`: regression-style test program for engine behavior
- `scripts/benchmark_fixed_depth.py`: fixed-depth UCI benchmark helper for comparing two binaries
- `scripts/build_futility_variants.py`: builds named AVX2 UCI binaries for fixed futility-margin tuples
- `scripts/tune_futility.py`: resumable fixed-node futility-margin proxy tuner
- `scripts/dedup_training_csv.py`: exact-row CSV dedup for large collector outputs using external `sort`
- `scripts/fastchess_sprt_config.example.json`: example config for SPRT runs
- `scripts/nnue_contract.json`: feature/model contract shared by training, export, and C++ inference
- `scripts/prepare_nnue_dataset.py`: sharded NNUE dataset preprocessor
- `scripts/run_fastchess_sprt.py`: fastchess SPRT wrapper for testing binaries or runtime NNUE nets
- `scripts/train_nnue.py`: PyTorch NNUE trainer for sharded datasets; hidden sizes are chosen here, not in dataset prep
- `scripts/export_nnue.py`: scaled quantized export to the generated C++ header and/or a runtime-loadable `.bin` artifact
- `scripts/run_nnue_workflow.py`: orchestration helper for dedup -> prepare -> train -> export
- `scripts/verify_nnue_workflow.py`: end-to-end smoke check for preprocess -> train -> export -> C++
- `engine_development_notes.md`: compact current-state notes and workflow reminders
- `Makefile`: build targets for release, AVX2 release, debug, validation, Windows, and NNUE workflow checks

Build outputs live under `build/`, and the checked-in NNUE export lives under `generated/`.
The built-in generated export is the fallback default; the engine can also load an explicit `--weights` file or a same-basename sidecar `.bin` beside the executable.

## Build

The project uses `g++` and `make`.

Windows x64 cross-compilation from Linux uses the MinGW-w64 POSIX toolchain:

```bash
sudo apt update
sudo apt install gcc-mingw-w64-x86-64-posix g++-mingw-w64-x86-64-posix
```

### Optimized build

Build the fast binaries used for normal perft runs:

```bash
make
```

This builds under `build/release/`:

- `perft`
- `perft_diag`
- `engine_tests`
- `chilo`
- `selfplay_collect`
- `eval_fen`
- `nnue_eval_bench`

These targets use:

- `-O3`
- `-DNDEBUG`

That means assertions are disabled and the binaries are suitable for performance measurement.

### AVX2 optimized build

Build Linux release binaries for newer x86-64 CPUs with AVX2:

```bash
make release-avx2
```

This builds under `build/release-avx2/` and uses:

- `-O3`
- `-DNDEBUG`
- `-DCHILO_AVX2`
- `-mavx2`

These binaries are not generic x64 binaries. They require an AVX2-capable CPU and may fail with an illegal-instruction error on older machines.

### Debug build

Build non-optimized binaries with debug symbols:

```bash
make debug
```

This builds under `build/debug/`:

- `perft_debug`
- `perft_diag_debug`
- `engine_tests_debug`
- `chilo_debug`
- `selfplay_collect_debug`
- `eval_fen_debug`

These targets use:

- `-O0`
- `-g`

Use this when debugging logic or stepping through the code.

### Validation build

Build binaries with the expensive full-state restoration check enabled:

```bash
make validate
```

This builds under `build/validate/`:

- `perft_validate`
- `perft_diag_validate`
- `engine_tests_validate`
- `chilo_validate`
- `selfplay_collect_validate`
- `eval_fen_validate`

These targets use:

- `-O0`
- `-g`
- `-DCHESS_VALIDATE_STATE`

Use this only for deep correctness debugging. It is much slower because it verifies that `doMove()` and `undo()` restore the complete position state after each recursive move.

### Windows x64 cross-build

Build Windows 64-bit release binaries from Linux:

```bash
make windows64
```

This builds under `build/win64/`:

- `perft.exe`
- `perft_diag.exe`
- `engine_tests.exe`
- `chilo.exe`
- `selfplay_collect.exe`
- `eval_fen.exe`

These targets use the MinGW-w64 POSIX cross-compiler and try to produce self-contained `.exe` files.
They are also stripped at link time to keep the shipped binaries smaller.

Build Windows 64-bit AVX2 release binaries from Linux:

```bash
make windows64-avx2
```

This builds under `build/win64-avx2/`. These `.exe` files require an AVX2-capable CPU.

## Run

### Perft CLI

```bash
build/release/perft "<fen>" <depth> [divide]
```

Examples:

```bash
build/release/perft "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1" 5
build/release/perft "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1" 2 divide
```

The output includes:

- node count per depth
- elapsed time
- nodes per second

### Divide diagnostics

Use the diagnostic helper to print sorted divide counts at any node reachable by a legal UCI move path:

```bash
build/release/perft_diag "<fen>" <depth> [move1,move2,...]
```

Examples:

```bash
build/release/perft_diag "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8" 2
build/release/perft_diag "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8" 2 c4f7
build/release/perft_diag "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8" 2 c4f7,e8f7
```

This is intended for isolating a bad subtree by comparing one branch at a time against a trusted reference.

### UCI Engine

Run the UCI engine:

```bash
build/release/chilo
```

Optional command-line helpers:

```bash
build/release/chilo --weights /path/to/weights.bin
build/release/chilo --version
```

If no explicit `--weights` path is given, `chilo` checks for a same-basename `.bin` sidecar in the executable directory, for example `chilo.exe` -> `chilo.bin`.

Supported commands are listed below. Use `uci` to see the options
advertised by the selected binary. The [UCI cleanup record](experiments/uci-cleanup-and-barbarossa-20261122.md)
documents the November 22 option changes and runtime hash sizing.

- `uci`
- `isready`
- `ucinewgame`
- `setoption name Hash value 64` sets the transposition table size in MiB (default 24, range 1–1024)
- `setoption name Rule50EvalDamping value false` (default) or `true`
- `setoption name SyzygyPath value /path/to/tables` (default `<empty>`)
- `setoption name SyzygyProbeLimit value 4` (default 4, range 0–5)
- `position startpos moves ...`
- `position fen <fen> moves ...`
- `go depth N`
- `go nodes N`
- `go movetime N`
- `go wtime WT btime BT [winc WI] [binc BI] [movestogo MTG]`
- `stop`
- `quit`

Current engine behavior:

- legal-move filtering on top of the existing pseudo-legal generator
- compact 4-byte `Move` representation
- Tiny NNUE evaluation with generated fallback weights from `generated/`
- optional runtime NNUE `.bin` loading with the same feature contract and arbitrary hidden size
- generated NNUE exports use configurable scaled integer quantization; the chosen scales and hidden size are recorded in `generated/generated_nnue_manifest.json`
- NNUE accumulator lanes are fixed white/black perspectives; inference feeds them to the dense layers as active/passive (side to move / opponent)
- iterative-deepening negamax alpha-beta
- transposition table with hash-based cutoffs and TT-move ordering
- TT probe before the quiescence handoff so deeper stored entries can skip frontier QS
- killer/history quiet-move ordering plus SEE-based capture bucketing
- PVS, null-move pruning, logarithmic quiet LMR, and configurable futility pruning through depth 7 (default margins `0,40,158,488,754` at depths 1–5)
- repetition-draw detection in main search and 50-move draw detection in main search + QS
- quiescence search with SEE-filtered captures and MVV-LVA ordering
- UCI LMR selection persists across searches and new games; switching schemes stops search and clears TT/heuristics while retaining position/repetition history

Prepare frozen profile comparisons with `scripts/prepare_search_match.py`; see
[preparation/start/resume usage](search-experiments.md#prepare-inspect-start-and-resume).
Cloud fixed-node screens default to SPRT [0,5], 120k nodes/move and 15k pairs;
local timed SPRTs use [0,2], concurrency 2 and explicit time control/pair cap.
Preparation builds and qualifies engines and writes configs/receipts without
starting matches. Use the prepared launcher to verify frozen inputs on start
and resume.

The additional policies affect `log_quiet` only; the first ordered legal move
and root remain unreduced. Both fixed-depth runners now accept explicit
per-engine UCI settings, allowing comparisons of one binary under different
policies. See [fixed-depth policy comparisons](search-experiments.md#fixed-depth-policy-comparisons)
for separate-policy examples, diagnostics and verified matrix recovery.

### Self-Play Collection

`selfplay_collect` reads one FEN per line, runs self-play from each start position, and writes `eval_fen,score,result` rows.

Example:

```bash
build/release/selfplay_collect \
  --fen-file data/start.fen \
  --output data/selfplay.csv \
  --depth 6 \
  --games-per-fen 1
```

Important behavior:

- it records evaluated leaf positions rather than the root position
- it skips noisy leaves that are terminal or in check
- it refuses to overwrite an existing output or debug-output file
- if `--seed` is omitted, it uses a time/process-derived RNG seed and prints it at startup
- it uses exact all-root scores only during the opening stochastic sampling window (`--sample-plies`)
- after that window it returns to normal root PVS and records only the chosen move's evaluated leaf
- it prints periodic progress lines with games, collected samples, elapsed time, rate, and ETA

### Fixed-node Self-Play Matches

The same executable has a single-worker match mode for two named futility
profiles using one engine and one explicitly loaded network. Start from
[`scripts/selfplay_match.example.json`](scripts/selfplay_match.example.json),
adjust its paths and settings, then run:

```bash
make selfplay_collect
build/release/selfplay_collect --match-config match.json --run-dir match-run
build/release/selfplay_collect --match-config match.json --run-dir match-run --resume
```

Each opening produces a color-reversed pair. The players have independent
search contexts and TT reuse between their own moves. Match mode uses normal
PVS, threefold repetition, fastchess-compatible adjudication and normalized
pentanomial SPRT. Its default budget is 120k nodes **per move**; there is no
game-level allocation yet. Results under node budgets need separate timed
strength confirmation.

Each player's `parameters` also accepts `"reverse_futility_enabled": true`
or `false` (omitted means false, regardless of compile-time defaults).
`reverse_futility_margin_per_depth` is an integer cp/ply margin (0–1,000,000;
default 150), and `reverse_futility_max_depth` is an integer depth (1–10;
default 3). For example, set both to `100` and `6`, respectively, for the
next deeper RFP screen. The cutoff is `staticEval - margin_per_depth * depth >= beta`.
To screen
RFP, use identical spsa150b margins `[0,40,158,488,754]` on both players and
enable it only for the challenger. The effective flag is frozen in the match
contract together with both numeric settings; changing any requires a new run.
Move records include per-depth `rfp_tries` and `rfp_cutoffs` arrays through
depth ten (index zero is unused). `rfp_tt_hits` counts eligible RFP evaluations
with a usable matching TT entry, not just TT cutoffs.

`reverse_futility_margin_model` defaults to `"linear"`. The opt-in
`"tt_nonlinear"` model uses `(min(45 + 4*depth,85) - (tt_hit ? 0 : 20))*depth`;
its default maximum depth is 10, inclusive, and the linear margin-per-depth
setting is unused. There are no improving, opponent-worsening, correction-history
or TT-move conditions. All existing safety guards and fail-hard returns remain.
The model name is frozen in the match contract. Old match executables must
remain available for their existing runs; new binaries are not resume-compatible.

`manifest.json` freezes the experiment; `games.jsonl` retains checksummed
completed games with all moves, scores, depths and nodes. `status.json` shows
progress and `results.json` records terminal outcomes, including inconclusive
game limits. To stop after the current pair, create `match-run/STOP` or send
SIGINT/SIGTERM on Linux. Remove `STOP` before resuming. Interrupted, incomplete
games replay from their opening; completed first games of pairs are retained.
Do not change the executable, weights, openings or settings during a run.

See the match-mode section in [futility-tuning.md](futility-tuning.md) for
the exact contract, defaults and recovery behavior. Run its short tests with
`make selfplay-match-tests`; the Windows build also includes match mode.

### Game-Outcome Bayesian Optimization

Futility tuning is **paused as of 2026-10-27**. The accepted best remains
spsa150b; the latest c07 timed test was game-cap inconclusive, not a promotion.
See [the closing assessment](futility-tuning.md#closing-assessment--2026-10-27)
for the full journey, parked candidates, source/version caveats and next steps.
The reusable tools below remain available; their examples are not instructions
to restart the completed experiments.

[`scripts/run_selfplay_bo.py`](scripts/run_selfplay_bo.py) orchestrates sequential
Linux matches against a fixed base, using the sibling tinibo v4 library and
NumPy. It minimizes `0.5 - paired_score` with each match's supplied
`score_mean_variance`; capped inconclusive matches are valid observations.
It is separate from the futility proxy/validation loop.

Start from [`scripts/selfplay_bo.example.json`](scripts/selfplay_bo.example.json).
The example specifies 30 measurements, 150 pairs each, 120k nodes/move,
spsa150b as base and two historical bootstrap matches. Preserve the exact
AVX2 executable used by those matches; rebuilding invalidates their imports.
Use a versioned frozen binary under `~/Tune/Engines` for a real run. First check
the config without launching matches:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 .venv/bin/python scripts/run_selfplay_bo.py run --config scripts/selfplay_bo.example.json --run-dir ~/Tune/search-matches/runs/gamebo-d5-150 --dry-run
```

Remove `--dry-run` to run. Add `--resume` for cron-safe continuation: it never
clears a requested stop. `stop --run-dir DIR` finishes the current measurement;
`resume --config CONFIG --run-dir DIR` explicitly clears that stop.
`status --run-dir DIR` shows the reserved match; its nested `status.json` and
`engine.log` show game progress. SIGINT/SIGTERM finish the current pair and
leave the unfinished measurement pending, not learned as a partial sample.

Actual-margin model/proposal bounds support narrower follow-up searches while
retaining broad historical observations. Such a follow-up is a **new run**
with imported completed match directories, not an edited resume config.
Repeats launch fresh seeded matches; there is no evaluation-cache shortcut.
The example limits repeats to `floor(0.25 * measurements)` and at most one
consecutive repeat; all observations remain in the model. Omitting
`repeat_policy` preserves unrestricted repeat selection. The report and proposal
logs show quota use, exclusions and fitted length scales.
[`scripts/prepare_selfplay_bo_followup.py`](scripts/prepare_selfplay_bo_followup.py)
verifies a stopped run and creates a fresh config importing all finished matches,
including repeats; by default it carries over the remaining measurement budget.
Driver/config changes require this fresh run, not an old-checkpoint resume.
The follow-up helper accepts `--gp-ard` (or `--no-gp-ard`) and
`--gp-length-scale-bounds LOW HIGH` to record a model change in the new config
and receipt while leaving the source run untouched.
The opponent is never automatically promoted and a fitted recommendation is
not confirmed timed-play strength. See [futility-tuning.md](futility-tuning.md)
for the import contract, storage and statistical caveats. Short verification:
`make selfplay-bo-tests` (requires tinibo v4 at the sibling source location).

#### Reusable measurement collection and preparation

For network transfers used only to bootstrap BO, export a compact summary
instead of transferring historical game journals:

```bash
python3 scripts/prepare_selfplay_bo.py export-bootstrap --config config/bo.json --store evidence --output-summary bootstrap.json
```

The exporter verifies the full local evidence once. `prepare --bootstrap-summary
bootstrap.json` accepts the trusted export without requiring those journals.
It pins its SHA-256 in the new config; startup/resume check that hash, the frozen
match contract, IDs/seeds, domain and paired-score statistics. This checksum
detects modification, not authenticity: transfer only exports from a trusted
verified source. Keep original full evidence in the backed-up local store.
Compact exports preserve independent repeats and their measured variances.
For a stopped-run continuation, `prepare_selfplay_bo_followup.py --kappa 0.1`
retains the compact bootstrap and finished new matches, records the proposal
policy change, and defaults to the original remaining measurement budget.
It refuses a running source or pending match. No historical journals need to
be transferred again, and no frozen source checkpoint/config is modified.
When collecting a BO run bootstrapped this way, `collect` copies only its new
full match evidence; the summary-only imports are already archived locally.
Merge these new records into that original store. New matches still retain
complete journals and support normal match-level recovery.

[`scripts/prepare_selfplay_bo.py`](scripts/prepare_selfplay_bo.py) separates
additive evidence collection from preparing a fresh optimizer. It does not
play games, restore checkpoints or modify source runs. Both commands use
`--config` as the template for this machine's frozen artifacts and match rules.
The project skill
[`chilo-selfplay-bo-preparation`](skills/chilo-selfplay-bo-preparation/SKILL.md)
documents local/cloud collection, merging, fresh runs and pair-cap transitions.

Collect completed observations from one or more BO run roots, individual match
directories or previously collected evidence stores:

```bash
python3 scripts/prepare_selfplay_bo.py collect --config ~/Tune/search-matches/configs/bo-d5-150p-03.json --source ~/Tune/search-matches/runs/bo-d5-150p-01 ~/Tune/search-matches/runs/bo-d5-150p-02
```

The default store is `config parent-parent/evidence`, normally
`~/Tune/search-matches/evidence`. Override it with `--store`. Repeating collection
is safe: measurement IDs deduplicate identical evidence, not margin tuples.
Independent repeats remain separate; different measurements sharing an opening
seed are rejected. Active BO sources contribute only their atomic state's
committed observations, never pending matches. All journals and summaries are
verified, copied into immutable per-ID folders and indexed under an OS lock.
The store retains only the four required match files and provenance, not logs
or old optimizer checkpoints. Interrupted index commits recover copied evidence.

For cloud transfers, collect **on the cloud first**, archive the entire evidence
store, and merge that copied store locally with `collect --source /copied/store`.
Then collect local runs into the same destination. The copied records have
relative paths and do not depend on the cloud folders. Alternatively,
`--path-map /old/root=/new/root` relocates observation paths in copied BO states.
`--executable`, `--weights`, `--openings` and `--tinibo-path` override remote
template paths before validation. Frozen artifact **hashes**, not paths or model
settings, determine match compatibility; rebuilding the engine is not equivalent.

Prepare a new experiment from the complete evidence store:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 .venv/bin/python scripts/prepare_selfplay_bo.py prepare --config ~/Tune/search-matches/configs/bo-d5-150p-03.json --output-config ~/Tune/search-matches/configs/bo-d5-next.json --seed 20261020 --measurements 30 --max-pairs 150
```

The omitted seed defaults to a fresh random 64-bit seed; the omitted new budget,
pair cap and model settings come from the template (no remaining-budget
subtraction). `--gp-ard`/`--no-gp-ard` and `--gp-length-scale-bounds LOW HIGH`
override the fresh model. A later `--max-pairs 1500` may reuse shorter compatible
measurements with their original uncertainties. Model-domain incompatibilities
are rejected, not silently filtered. `--run-dir` defaults to
`output parent-parent/runs/output stem`. Preparation prints that directory and
writes a `.preparation.json` receipt; it refuses existing outputs/nonempty runs.
Starting a match remains a separate `run_selfplay_bo.py run` operation. Preserve
the evidence store because the prepared bootstrap list references it.

### Eval CLI

Evaluate one or more FENs directly with the compiled engine:

```bash
build/release/eval_fen "4k3/8/8/8/8/8/8/3QK3 w - - 0 1"
build/release/eval_fen --weights /path/to/weights.bin "4k3/8/8/8/8/8/8/3QK3 w - - 0 1"
```

Like `chilo`, `eval_fen` also checks for a same-basename sidecar `.bin` if no explicit `--weights` path is given.

### NNUE Evaluation Benchmark

Measure rebuilt and incremental NNUE evaluation throughput without including
process startup or FEN parsing:

```bash
build/release-avx2/nnue_eval_bench \
  --weights /path/to/weights.bin \
  --passes 200000 \
  --mode both
```

Use `--fen-file /path/to/positions.fen` to replace the built-in representative
position set. The benchmark verifies rebuilt and incremental evaluation parity
before timing and reports a checksum for comparing binaries.

### Tests

Run the optimized test binary:

```bash
build/release/engine_tests
```

Run the validation test binary:

```bash
build/validate/engine_tests_validate
```

### Search Benchmarking

Compare two UCI binaries at a fixed search depth:

```bash
python3 scripts/benchmark_fixed_depth.py \
  --baseline /path/to/old/chilo \
  --candidate /path/to/new/chilo \
  --depth 6 \
  --runs 5 \
  --warmups 1 \
  --output-dir /tmp/chilo-bench/results
```

Benchmark a FEN file with the same runtime NNUE net for both engines:

```bash
python3 scripts/benchmark_fixed_depth.py \
  --baseline ~/NNUE/Engines/chilo-0.6.3-avx2 \
  --candidate ~/NNUE/Engines/chilo-0.6.10-avx2 \
  --weights ~/NNUE/Nets/chilo-g3t5.bin \
  --fen-file ~/Tune/open-moves/open-moves.fen \
  --max-positions 50 \
  --depth 10 \
  --runs 1 \
  --warmups 0 \
  --output-dir /tmp/chilo-bench/mvvlva-corr
```

Use `--offset`, `--sample-rate`, and `--seed` to select different FEN subsets. Use
`--baseline-weights` or `--candidate-weights` only when comparing different nets.

### Futility Candidate Probing

`futility_probe` searches every input position with the same hard cumulative
node budget and writes one JSON Lines record per position plus a final summary.
Inputs may be plain FEN files or CSV files whose first column is `fen`,
`eval_fen`, or `root_fen`.

```bash
build/release-avx2/futility_probe \
  --weights /path/to/net.bin \
  --nodes 300000 \
  --futility-margins 100,350,550,750,950,1150,1350 \
  --output /tmp/futility-100-350-550-750-950-1150-1350.jsonl \
  positions.csv
```

The margin list length selects the maximum futility depth, from 1 through 7.
Each position starts with isolated TT and draw-history state. `nodes` includes
work from the interrupted final iteration, while `completed_nodes`,
`completed_depth`, score, best move, and PV describe the last fully completed
iteration. A budget too small to finish depth 1 reports depth 0 and a legal
fallback move. Use `--overwrite` explicitly to replace an existing output.
For the score-regret tuning reference, use `--per-root-reference`. It runs the
ordinary baseline first, sets a per-position target depth from that result, and
then searches every legal root move independently with a full window and the
same node cap. It writes a normal baseline JSONL plus a reference JSONL. A
position is rejected immediately if any root cannot reach the target, so a
reference file never retains a partial root-score map.

```bash
build/release-avx2/futility_probe \
  --per-root-reference \
  --baseline-nodes 120000 \
  --reference-nodes-per-root 480000 \
  --reference-depth-gap 2 \
  --futility-margins 120,240,360 \
  --baseline-output probes/baseline.jsonl \
  --output probes/reference.jsonl \
  --report-every 100 \
  --overwrite \
  positions.csv
```

Reference progress is emitted to stderr so the JSONL stream stays valid. Each
reference record states whether it is `complete`, `rejected`, or `terminal`;
rejections retain their failed root-move diagnostics. The legacy
`--all-root-scores` option remains available as a raw full-root diagnostic, but
the tuner anchor uses the per-root mode.

Use `scripts/tune_futility.py` to expand margin families, run a deeper
all-root-score reference and equal-budget candidates, then rank candidates by
their normalized reference-root score regret. A minimal configuration is:

```json
{
  "candidate_nodes": 300000,
  "reference_nodes_per_root": 480000,
  "reference_depth_gap": 2,
  "reference_report_every": 100,
  "score_scale": 600,
  "baseline_margins": [120, 320, 550],
  "shortlist_size": 15,
  "explicit_candidates": [[100, 350, 550, 750, 950]],
  "families": [
    {
      "type": "linear",
      "depths": [3, 5, 7],
      "slopes": [100, 120, 140, 160, 180],
      "intercepts": [-50, 0, 50, 100]
    }
  ]
}
```

`probe`, `inputs`, and `weights` are optional execution defaults that may also
be placed in this config; their relative paths are resolved from the config
file. Command-line `--probe`, one or more `--input`, and `--weights` override
their respective defaults. Use `--no-weights` to force the built-in net even
when the config supplies `weights`.

`reference_probe` is optional and defaults to `probe`. Set it when the
expensive per-root anchor is produced on another platform, for example with a
Windows probe while ordinary candidate probes later run on Linux. The anchor
manifest records the reference executable; the candidates manifest records the
candidate executable separately.

Power families use `"type": "power"` with `scales` and `exponents`.
Explicit and generated tuples must have 1-7 nonnegative, nondecreasing
margins. Inspect the expansion without running searches:

```bash
python3 scripts/tune_futility.py \
  --config /path/to/futility-tuning.json \
  --dry-run
```

Run the sweep with one or more FEN/CSV inputs:

```bash
python3 scripts/tune_futility.py \
  --config /path/to/futility-tuning.json \
  --probe build/release-avx2/futility_probe \
  --input positions.fen \
  --weights /path/to/net.bin \
  --run-dir /tmp/chilo-futility/run-01 \
  --jobs 4
```

The anchor uses `--per-root-reference`, which searches every root move with a
full alpha-beta window to the baseline depth plus the configured gap, with an
independent node cap per root. Only complete reference records retain the
`root_scores` map; normal candidate records remain PVS-only and do not contain
that map. For every candidate-selected move, the tuner maps its reference score
through `tanh(score / score_scale)` (with winning/losing mates mapped to `+1`/
`-1`) and computes regret versus the best reference-root score. The shortlist
uses the fixed anchor-derived trusted subset: positions where the reference
completed at least one more nominal ply than the equal-budget baseline. It then
orders strictly by trusted-subset mean regret, P90 regret, median regret, then
the margin tuple. Full-corpus regret, move agreement, raw score error, depth,
mate-claim diagnostics, elapsed time, and futility counts remain diagnostics.

The script keeps the durable reference memory and candidate work in the same
run directory. By default `--phase all` first runs the anchor and then the
candidates. To split an expensive sweep, run:

```bash
python3 scripts/tune_futility.py --config /path/to/futility-tuning.json --run-dir /tmp/chilo-futility/run-01 --phase anchor
python3 scripts/tune_futility.py --config /path/to/futility-tuning.json --run-dir /tmp/chilo-futility/run-01 --phase candidates --jobs 4
```

The anchor phase writes `probes/reference.jsonl`, the durable per-position
memory of every root move and its reference score, and `probes/baseline.jsonl`.
An anchor-only config needs only the budgets and baseline margins; candidate
families can be added later for the candidate phase.
`anchor_manifest.json` fingerprints only their shared basis: the resolved
probe, inputs, weights, node budgets, and baseline margins. You may then change
linear/power families or explicit candidates and rerun `--phase candidates`
without repeating the anchor. A changed engine binary, net, input, budget, or
baseline margins is rejected and requires a new run directory. The candidate
phase records the exact anchor and JSONL hashes it consumed, together with the
trusted-set rule, count, and deterministic position-key hash, in
`candidates_manifest.json` and updates `results.json`, `results.csv`,
`shortlist.json`, and `report.md`. The proxy only screens candidates: use SPRT
to establish playing strength.

For SPRT candidates, use `scripts/build_futility_variants.py` with a
`chilo.futility_variants.v1` manifest. It compiles each tuple in an isolated
build directory and copies a short-code binary such as
`chilo-0.7.5-f01-avx2` to the configured engine directory. The manifest is
the authoritative mapping from code to margins; NNUE weights remain a
fastchess `--weights` argument.

```bash
python3 scripts/build_futility_variants.py \
  --manifest ~/Tune/futility/futility-sprt-g4t1-64x8-d3-d5-first.json
```

The builder refuses to replace existing binaries unless `--overwrite` is
supplied and writes a build receipt beside the manifest with source revision,
build commands, and output hashes. Use `--dry-run` to validate a manifest and
inspect its planned commands without compiling.

### Continuous Futility Optimization

`scripts/run_futility_loop.py` runs resumable, cron-safe development and pooled
validation phases against a fixed artifact/population contract. It maintains
a screening queue for manually run SPRT tests; only the operator records SPRT
outcomes and changes the proven starting base. Use
`scripts/futility_loop.example.json` for the default Pareto backend or
`scripts/futility_loop_bo.example.json` for opt-in Bayesian development.
These examples require real artifact paths and the existing initialization
when reconfiguring a loop; they are not ready-to-run replacements.

BO uses mean normalized regret on G3-SR4 only, not validation or Elo labels.
It imports compatible completed measurements and uses the sibling tinibo
library, pinned into remote packages with its numerical environment. BO
proposals are sequential (`search.workers: 1`); development and validation
selection policies remain separate. Current ARD Matérn-5/2 LCB uses
`kappa=0.5` and a local candidate pool. The ten-seed measured-pool comparison
did not establish a clear replacement policy or prove game-strength gains.

Read [futility-tuning.md](futility-tuning.md) for the stop/reconfigure/resume
procedure, pilot results, tinibo handovers, numerical replay constraints and
scaling/refitting guidance. The local data-store
`~/Tune/futility/validation/README.md` describes the canonical development and
selection populations: 22,825 trusted development positions and 141,099 pooled
selection positions across eight shards. Do not merge incompatible probe/net/
budget/corpus contracts when reusing observations after engine changes.

### Fastchess SPRT

Use `scripts/run_fastchess_sprt.py` to run resumable two-engine SPRT matches through `fastchess`.
Most fixed settings live in a JSON config; command-line options usually only select engine A, optional runtime NNUE nets, names, run directory, and SPRT profile. Engine B can live in the config as the stable base engine.

Start from the example config:

```bash
cp scripts/fastchess_sprt_config.example.json /tmp/chilo-sprt-config.json
```

Then edit paths and common match settings in that copy.
You can also point the wrapper at that config through `FASTCHESS_SPRT_CONFIG` and omit `--config` on later runs.
The config supports `engine_root` and `weights_root`, so relative engine and net paths can be resolved from stable folders instead of the current shell directory.
If `engine_b` is defined in the config, `--engine-b`, `--name-b`, and `--net-b` become optional and only act as overrides.
The wrapper also accepts `opening.format` set to `fen`; in that case it converts the FEN file to a normalized EPD file inside the run directory and passes that generated file to fastchess. This is useful for one-FEN-per-line books. Invalid FEN fullmove counters below `1` are written as `fmvn 1`, because fullmove `0` makes fastchess produce bogus PGN move numbers.

Example dry-run:

```bash
FASTCHESS_SPRT_CONFIG=/tmp/chilo-sprt-config.json \
python3 scripts/run_fastchess_sprt.py \
  --run-dir /tmp/chilo-sprt/candidate-base \
  --engine-a chilo-candidate \
  --net-a candidate.bin \
  --name-a candidate \
  --sprt normal \
  --concurrency 4 \
  --dry-run
```

`concurrency` and `force_concurrency` can live in the JSON config. For one-off runs, override them with `--concurrency N`, `--force-concurrency`, or `--no-force-concurrency`.
Without `--run-name`, the wrapper now uses `<name-a>-<name-b>` as the default run directory name under `work_root`.

Remove `--dry-run` to start the match. The run directory is created if needed and uses fixed filenames:

- `fastchess_state.json` for fastchess autosave/resume state
- `games.pgn` for PGN output when enabled in the config
- `fastchess.log` for fastchess logs when enabled in the config
- `fastchess_command.json` for the exact command and resolved inputs

By default, the wrapper resumes when `fastchess_state.json` exists and starts a new run otherwise. Use `--new` to require a fresh run, `--resume` to require an existing state file, or `--force-new` to archive old run files and start over.
If the run is interrupted, the wrapper exits cleanly and prints a recovery command. You can also resume from the state file path alone:

```bash
python3 scripts/run_fastchess_sprt.py \
  --resume-state /tmp/chilo-sprt/candidate-base/fastchess_state.json
```

This reads `fastchess_command.json` from the same run directory and starts fastchess with absolute state paths, so the original engine/net/config command line does not need to be retyped.

### NNUE Python Workflow

Create the local Python environment with CPU-only PyTorch:

```bash
make python-env
source .venv/bin/activate
```

For raw collector outputs, optional exact-row dedup is handled as a separate external-sort step:

```bash
.venv/bin/python scripts/dedup_training_csv.py \
  --input data/run1.csv data/run2.csv \
  --output data/merged-dedup.csv \
  --sort-buffer-size 50% \
  --overwrite
```

This keeps dedup outside the trainer/preprocessor and scales better for large multi-file corpora. It removes only exact duplicate `eval_fen,score,result` rows; it does not collapse positions by FEN alone.

Preprocess one or more collector CSV files into a sharded dataset:

```bash
.venv/bin/python scripts/prepare_nnue_dataset.py \
  --input data/run1.csv data/run2.csv \
  --output-dir data/nnue_dataset \
  --samples-per-shard 1000000 \
  --validation-fraction 0.05 \
  --overwrite
```

The preprocessor accepts both normal headered collector CSVs and headerless `sort | uniq` outputs that still have raw `eval_fen,score,result` rows.

Train the current tiny NNUE on the sharded dataset:

```bash
.venv/bin/python scripts/train_nnue.py \
  --dataset data/nnue_dataset \
  --output-dir data/nnue_training \
  --epochs 8 \
  --batch-size 256 \
  --hidden-size 64 \
  --hidden2-size 32 \
  --lr-schedule cosine \
  --min-learning-rate 0.0001
```

The default hidden sizes come from `scripts/nnue_contract.json` and are currently `64` and `32`. Prepared datasets are feature caches and are not tied to hidden sizes; checkpoints and exported weights are. The `random` initializer is fan-in-aware for the sparse accumulator, second hidden layer, and output layer; its scales depend on each layer's effective input count, not the total network parameter count. Use `--lr-schedule constant`, `step`, or `cosine` to control learning-rate decay over a run.

`--resume-checkpoint` loads model weights, initializes a fresh AdamW optimizer,
and starts the requested learning-rate schedule from its first step. When
testing extra epochs on the same data and objective, use the prior ending
rate as a control. Treat a higher restart rate as a separate variable and
compare each run with the starting checkpoint on identical validation data.
See the [G4 continuation results](experiments/nnue-common-target-comparison.md#g4-126-18-training-continuation).

**Future improvement.** Add a stateful training resume path to
`scripts/train_nnue.py` and expose it through `scripts/run_nnue_workflow.py`.
Save model and AdamW state, the completed epoch or step, the original
learning-rate schedule and its position, and the random and data-order state
needed to resume an interrupted run. Preserve weights-only warm starts for
existing checkpoints. Verify a resumed run against an uninterrupted run with
the same training configuration.

Export the best checkpoint back into generated C++ fallback weights and/or a runtime-loadable `.bin`:

```bash
.venv/bin/python scripts/export_nnue.py \
  --checkpoint data/nnue_training/best.pt \
  --dataset-dir data/nnue_dataset \
  --validation-samples 256 \
  --tolerance 256 \
  --output-header generated/generated_nnue_weights.h \
  --output-manifest generated/generated_nnue_manifest.json \
  --output-bin data/nnue_training/weights.bin
```

Run the Python smoke tests and the end-to-end training/export/C++ verification:

```bash
make nnue-python-tests
make nnue-verify
```

For repeated operator runs, use the orchestration wrapper instead of typing each phase manually:

```bash
.venv/bin/python scripts/run_nnue_workflow.py \
  --input /tmp/chilo-uniq.csv \
  --output-root /tmp/chilo-train1 \
  --dedup-mode none \
  --samples-per-shard 1000000 \
  --epochs 2 \
  --batch-size 256 \
  --device cpu
```

It can also:

- reuse an existing prepared dataset via `--dataset`
- run exact-row dedup first via `--dedup-mode exact-row`
- export to custom locations via `--output-header` / `--output-manifest`
- temporarily swap the generated engine weights and run `engine_tests_debug` via `--verify-engine`

The workflow wrapper defaults to a looser export drift tolerance (`--tolerance 256`) than the low-level exporter so short real-data training runs can still complete a first quantized export.

`make nnue-verify` uses the current default parity positions:
- `startpos`
- one complex middlegame
- one tactical position

To benchmark the alternate TT replacement policy, rebuild with:

```bash
make clean
make EXTRA_CPPFLAGS=-DCHILO_TT_ALWAYS_OVERWRITE=1
```

## Common Targets

```bash
make                 # optimized release binaries plus release tests
make release-avx2    # optimized Linux binaries requiring AVX2
make debug           # debug binaries
make validate        # debug binaries with full state validation
make windows64       # Windows x64 release binaries (.exe) via MinGW-w64
make windows64-avx2  # Windows x64 release binaries (.exe) requiring AVX2
make selfplay_collect # build only the release self-play collector
make clean           # remove build artifacts
```

## Notes

- Use `build/release/perft` for benchmarking.
- Use `build/release-avx2/chilo` or `build/win64-avx2/chilo.exe` only on AVX2-capable machines.
- Use `scripts/benchmark_fixed_depth.py` when comparing fixed-depth search speed between engine versions.
- Use `scripts/run_fastchess_sprt.py` for longer fastchess SPRT tests between versions or runtime NNUE nets.
- Use `build/debug/perft_debug` for ordinary debugging.
- Use `build/validate/perft_validate` only when investigating `doMove()` / `undo()` state corruption or move-generation bugs.
- Use `build/release/chilo` or `build/validate/chilo_validate` when testing UCI integration or shallow playing strength.
- Use `file build/win64/chilo.exe` after `make windows64` if you want a quick confirmation that the output is a PE32+ Windows binary.
- Use `file build/win64-avx2/chilo.exe` after `make windows64-avx2` for the AVX2 Windows binary.

Set `SyzygyPath` to enable tablebases. The playing search uses root DTZ and
interior WDL fallback with shared TT keys, with a four-piece probe limit.
An empty path or a zero probe limit disables tablebases. The
[Syzygy guide](experiments/syzygy-wdl.md) describes search and selfplay setup.
