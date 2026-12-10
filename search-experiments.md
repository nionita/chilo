# Search experiment branches, profiles and checkpoints

Adopted 2026-11-14. This is the current workflow; `AGENTS.md` contains the
agent-facing rules. Historical experiments retain their original settings and
conclusions.

## Working baseline and evidence

Use `search-08-lmr-depth` as the working UCI baseline. It adds 0.40 / 5
remaining-depth scaling to PV-before quiet LMR. The operator adopted
this setting after a capped 120k-node test on the earlier
`search-04-see-checks` framework. See the
[LMR adoption record](experiments/lmr-depth-scaling.md#adoption).
It inherits the `search-07-pve` shared piece table
`185 / 760 / 760 / 1010 / 1497` for pawn, knight, bishop, rook and queen.
See the [piece-value adoption record](experiments/nnue-piece-values.md#adoption).
It inherits `search-06-qs-delta500` and its calibrated
+500 quiescence delta pruning with checking captures, promotions and check
evasions exempt. See the [delta adoption record](experiments/qs-delta500-adoption.md).
It inherits `search-05-partial-root`, which selects the best
completed root move at the interrupted depth when one is available. It inherits
the SEE-gated extensions, frontier QS checks, PV-before quiet LMR, passed-pawn
protection, spsa150b futility, legacy NMP, RFP off, all QS promotions and frozen
g4t4 from `search-04-see-checks`. See the
[adoption record](experiments/partial-root-result.md#adoption).
Keep `search-05-partial-root`, `search-04-see-checks`, `search-03-checking`, `search-02-pv-before`,
`search-01-logquiet` and `search-00-legacy` as earlier references.
Fresh preparations fix the LMR scheme to `log_quiet`, passed pawn policy to
`exclude_all`, and quiescence promotion policy to `all`. Profiles and match
configs may declare those values explicitly. Use the archived binary and
runner when a historical test selects a retired policy.

The operator adopted PV-before on 2026-11-18 after H1 at 10+0.1
(+17.50 +/- 5.80 Elo, 8,248 games), following H1 at both fixed node budgets of
120k and 480k. See `lmr-log-quiet.md` for the individual results and evidence.
The historical NMP bootstrap test finished game-cap inconclusive at 52,000
games (LLR 2.49 within +/-2.94) on a different c07/RFP-enabled basis; it does
not change these profiles, and its artifacts remain frozen. See
`experiments/nmp-parameter-followup.md` for the final evidence.

The [2026-11-20 search handoff](experiments/search-handoff-20261120.md)
records the Syzygy results, audited match configurations, and open experiments.
The [four-piece tablebase adoption](experiments/syzygy-01-dtz-wdl-shared-tt4.md)
records the subsequent decision to use root DTZ plus interior WDL with shared
TT keys for tablebase-enabled play. The
[UCI cleanup and Barbarossa record](experiments/uci-cleanup-and-barbarossa-20261122.md)
documents runtime `Hash`, the current UCI option set, and the longer timed matches.

Search methods interact. An aggressive reduction can behave differently after
history, ordering, pruning or network changes. Fixed-node and short-control
results therefore guide exploration; periodic longer-control comparisons assess
whether accumulated changes continue to help. No single short-control result
establishes safety or strength across all time controls.

## Git roles and initial references

| Reference | Role |
|---|---|
| `main` | Existing release/checkpoint lineage; updated only by an explicit release decision |
| `develop` | Shared current engine framework, tools, diagnostics and selectable implementations |
| `baseline/search-00-legacy` | Immutable source snapshot; select `search-00-legacy.json` |
| `baseline/search-01-logquiet` | Immutable source snapshot; select `search-01-logquiet.json` |
| `baseline/search-02-pv-before` | Earlier PV-before checkpoint with both checking options off |
| `baseline/search-03-checking` | Earlier checkpoint with bounded check extensions |
| `baseline/search-04-see-checks` | Earlier checkpoint with SEE-gated extensions |
| `baseline/search-05-partial-root` | Earlier UCI baseline with partial-root results |
| `baseline/search-06-qs-delta500` | Earlier UCI baseline with calibrated +500 quiescence delta pruning |
| `baseline/search-07-pve` | Earlier UCI baseline with the equal-minor shared piece table |
| `baseline/search-08-lmr-depth` | Working UCI baseline with 0.40 / 5 LMR depth scaling |
| `evidence/lmr-logquiet-cloud-20261114` | Evidence-recording commit `80af48b`, before workflow adoption |

Create `exp/<idea>` from current `develop` when the experiment is specified.
See the [2026-12-04 closeout](experiments/branch-closeout-20261204.md) for
where the retired experiment refs are preserved.

The two baseline tags deliberately identify the same code: that code supports
both LMR schemes. A tag must always be accompanied by the named profile. Tags
are not moved to follow future tooling or source changes. The evidence tag
points to the original result notes; it is not a timed-strength acceptance tag.

## Explicit profiles

The `experiments/profiles/search-*.json` files are committed specifications
consumed by `scripts/prepare_search_match.py`. The older baseline profiles record the progression of LMR policies.
Margin arrays list depths
1–5: the leading zero in `[0,40,158,488,754]` is intentional, not a depth-zero
placeholder. The frozen network is selected by SHA-256, not a mutable alias.

The `piece_values` field identifies a supported compiled table in pawn,
knight, bishop, rook and queen order. Omission selects the classic pre-pve
table for existing profiles. Local timed preparations can compare different
tables. A cloud selfplay executable uses one compiled table for both players.

Fresh experiments can use the adopted defaults and override the settings
under test. Match preparation still records the full effective configuration.
Fixed-node match JSON requires explicit weights and futility margins. An
omitted or explicit PV-before setting resolves to `subtract_one_before_clip`.
New profile preparations require the explicit value because older profiles
used omission for PV exclusion.
`SearchLimits.parameters` and per-player selfplay match JSON support
futility, RFP, `lmr_depth_scaling`, and the independent `qs_frontier_checks`
option. Depth scaling accepts a nonnegative `coefficient` and a positive
`anchor`. Omission in a named profile or fixed-node match JSON selects scaling
off, preserving the historical meaning of those inputs. Timed preparation
compiles the specified defaults into each engine. Cloud selfplay selects the
tuple per player and journals the count of scouts whose depth it changed.
Ordinary builds default to 0.40 / 5. Direct UCI runs can override the tuple
with `--lmr-depth-coefficient` and `--lmr-depth-anchor` at startup.
UCI exposes frontier checks as `QSFrontierChecks`. New named profiles declare
`"check_extension_policy": "nonnegative_see"`. Direct selfplay configs
inherit and record this fixed policy. Historical profiles and runs use their
original executables and runners.
Gated/dynamic NMP remains compile-time
selectable. The preparation tool uses the Makefile and futility variant helper
to compile settings explicitly. Tagged profile files retain their original
pending-support metadata as historical specifications.

The materializer resolves supported settings into build flags/runtime
parameters, qualifies the engines, and freezes runnable configs and artifact
hashes. It rejects unsupported settings and compile overrides. Profile definitions do not own a
single time control, opening seed or test budget: each measurement records those
separately. A new adoption gets a new profile ID and tag and updates the
corresponding build defaults. Keep tagged profiles and fingerprinted runs as
frozen records.

## Prepare, inspect, start and resume

Commit all source/tool changes before preparation. Both players use the current
clean committed checkout, with each profile's minimum implementation commit
verified as an ancestor. `source_ref` records baseline provenance; it does not
check out old code. Preparation supports explicit depth-one-first futility arrays,
logarithmic LMR with PV-before, selectable frontier checks, RFP off and legacy NMP,
with an exact network hash.
Timed preparation additionally supports the existing three-parameter
gated/dynamic NMP formula described below.
Both presets accept plain four/six-field FEN books, ignoring blank/comment
lines. They require unique entries and enough entries for the requested pair
cap; they never repeat a short book to reach a cap.

Cloud preparation defaults to 120,000 nodes/move, 15,000 pairs, normalized
SPRT [0,5], alpha/beta .05 and the single-worker selfplay runner.
The cloud runner takes `partial_root_result` from each player's profile and
defaults to completed iterations when the setting is omitted. When enabled,
the runner can play a move from an interrupted iteration and still uses the
last fully completed iteration's score for draw and resignation adjudication.
For this example, copy `search-04-see-checks.json` to the candidate path,
give the candidate a distinct `id`, and apply the supported setting under test.

```bash
python3 scripts/prepare_search_match.py \
  --candidate /tmp/candidate-profile.json \
  --control experiments/profiles/search-04-see-checks.json \
  --preset cloud-fixed-nodes \
  --weights ~/Tune/nmp/artifacts/chilo-g4t4-64x8.bin \
  --book ~/Tune/open-moves/open-moves-unique.fen \
  --opening-seed 20261114 --output /tmp/search-cloud-review --dry-run
```

Remove `--dry-run` to build and prepare at that fresh path. `--nodes` and
`--pairs` explicitly override the cloud budgets. Dry runs print resolved
settings and build commands without creating an output directory, compiling
or writing local import bytecode. Existing output directories are refused,
including incomplete failed preparations; inspect retained build logs and
choose a new path after correcting a failure.

For a timed preparation, replace the preset/output arguments with:

```text
--preset local-timed --tc 10+0.1 --pairs 15000
--fastchess /usr/local/bin/fastchess --output /tmp/search-timed-review
```

Timed preparation requires explicit `--tc` and `--pairs`. It uses concurrency
2 and normalized SPRT [0,2], alpha/beta .05. Each engine receives its own
explicit UCI `PartialRootResult` option. Earlier profiles that
omit `partial_root_result` resolve it to `false`. Both presets retain resign 3 moves/600 cp, draw
from move 34 for 8 moves/20 cp, and maxmoves 200. A pair cap reached before a
boundary remains inconclusive.

Build directories are keyed by source, compiler identity and compile settings.
Margins are compiled with a separate depth-zero slot, so profile
`[0,40,158,488,754]` becomes `0,0,40,158,488,754,0,0` in the C++ array.
UCI qualification loads the frozen network and checks the fixed PV-before
diagnostic and reduction counters. Cloud preparation also validates the complete selfplay configuration,
book and weights with `--validate-only`, without creating a run. Timed
preparation saves the wrapper's dry-run fastchess command. The installed
fastchess has no native dry-run option, so preparation never executes that
command as a tournament.

Each prepared directory contains `candidate.json`, `control.json`, engines,
`weights.bin`, `openings.fen`, `match.json`, qualification/build logs,
`preparation.json`, `launch.py` and `COMMANDS.txt`. Timed preparations also
copy fastchess and its Python wrapper. The receipt records source/compiler/build
identities, resolved profiles, frozen-file hashes, budget, adjudication, seed,
cap and stopping rule. Profile hashes identify the frozen copies, not later
repository files. These are preparations for the current Linux AVX2 host with
absolute paths, Python and normal system-library dependencies; moving the
directory requires a fresh preparation. This is not a remote deployment package.

Inspect the receipt/config and commands, then use the frozen launcher:

```bash
python3 /tmp/search-cloud-review/launch.py verify
python3 /tmp/search-cloud-review/launch.py dry-run
# Only when the operator authorizes playing games:
python3 /tmp/search-cloud-review/launch.py start
python3 /tmp/search-cloud-review/launch.py resume
```

The launcher verifies frozen inputs before either start or resume. Start refuses
an existing `run` directory; resume uses the existing runner's journal/state
validation. Changed frozen profiles, config, executables, network, book or runner
are refused before a runner starts. Later repository changes do not affect an
unchanged prepared run. Keep `preparation.json` as the trusted receipt; hashes
check integrity, not authenticity. Do not bypass the launcher or hand-edit a
receipt to continue a changed contract. Use a new preparation for changed inputs.
Preparation never starts games, uploads packages, modifies old runs or changes
immutable baseline tags.

## Capture search decisions in diagnostic matches

Set `option.SearchTrace=true` on each Chilo player you want to trace. For a
fresh fastchess diagnostic run, set `-log file=fastchess.log level=trace
engine=true` so the log retains the incoming `position` and `go` commands
alongside Chilo's output. If using a copied local launcher, replace its
`-log` arguments before freezing the run. Keep the engine log with the match
receipt and PGN. Search tracing defaults to off.

Each traced search emits one `info string search_trace v=1` line immediately
before `bestmove`. The space-separated fields record `stop`, `elapsed_ms`,
`nodes`, and the last completed result under `completed_depth`,
`completed_move`, `completed_score`, and `completed_nodes`. A stop inside
a root iteration also fills `interrupted_depth`, `completed_root_moves`,
`interrupted_move`, `partial_move`, `partial_score`, and `partial_bound`.
The candidate is available even when `partial_mode=false`. Read `selected_move`
and `selected_partial` to tell which result Chilo used. Scores use `cp:NN`
or `mate:NN`. Unavailable depths, moves, and scores use `none`.

`nodes` includes work after the last completed iteration. A stop between depths
reports the stop reason with no interrupted root move. The logged node count
is a replay budget. The log does not serialize the transposition table.

## Existing NMP formula: parameters and timed follow-ups

`search.nmp_scheme` may be `legacy` or, for `local-timed`, `gated_dynamic`.
The latter requires exactly these integer `search.nmp_parameters`:

```json
{"eval_offset": -51, "eval_depth_multiplier": 5, "reduction_base": 4}
```

`required_compile_defines` must contain only `CHILO_NMP_GATED_DYNAMIC`, set
to 0 for legacy or 1 for gated/dynamic. Arbitrary compile overrides are refused.
The materializer emits all effective NMP defines explicitly. Supported ranges
match the implementation: offset -1,000,000..1,000,000, depth multiplier
0..1,000,000, reduction base 1..64. These are validation limits, not a tuning plan.
The existing shape and fixed constants remain:

- Original eligibility: non-PV, not in check, depth at least 2, null allowed,
  and non-pawn material for the side to move.
- Additional gate: `beta >= -2000` and
  `staticEval >= beta - eval_depth_multiplier * depth + eval_offset`.
- Total reduction including the null ply:
  `R = reduction_base + depth/4 + max((staticEval-beta)/512, 0)` using integer
  division; child depth is `depth-R`. There is no additional null-ply subtraction.

No alternate NMP shapes or configurable fixed divisors/beta floor are added.
Profiles `exp-nmp-bootstrap.json` (`[-100,21,4]`) and `exp-nmp-bo.json`
(`[-51,5,4]`) differ from `search-01-logquiet` only in NMP. Neither is adopted.
Their historical node measurements and bootstrap timed SPRT used a different
c07/RFP-enabled/legacy-LMR framework. The SPRT reached its 52,000-game cap
inconclusive, with LLR +2.49 inside ±2.94. See
[the NMP closeout](experiments/nmp-parameter-followup.md#final-closeout--recorded-2026-11-16).

Timed preparation builds a distinct executable for each compile-time tuple,
records effective defines in build identities and `resolved_nmp` in the receipt,
and verifies the compiled scheme/parameters reported by UCI plus nonzero NMP
attempts in a short qualification search. The NMP parameters are compiled
into each engine.

For a fresh BO-tuple comparison, derive the candidate from
`search-05-partial-root.json`. Give it a distinct ID and copy only the NMP
scheme, parameters and required compile defines from `exp-nmp-bo.json`:

```bash
python3 scripts/prepare_search_match.py \
  --candidate /tmp/nmp-bo-current.json \
  --control experiments/profiles/search-05-partial-root.json \
  --preset local-timed --tc 6+0.1 --pairs 23535 \
  --weights ~/Tune/nmp/artifacts/chilo-g4t4-64x8.bin \
  --book ~/Tune/open-moves/open-moves-unique.fen \
  --opening-seed 20261115 --output /tmp/nmp-bo-timed-review --dry-run
```

Remove `--dry-run` to prepare after reviewing the settings. Builds use one
compiler job; use `nice -n 19` for preparation alongside an active local match.
This is a new normalized [0,2] comparison, not continuation of the historical
NMP SPRT. The current unique book has 23,535 entries, limiting this preparation
to 47,070 games without repeating openings (the old run's cap remains 52,000).
Inspect the frozen receipt and launcher commands before any authorized
start. Use a fresh directory for different parameters or a different opponent.

Cloud fixed-node preparation refuses gated/dynamic NMP, even when both profiles
request it: the shared selfplay binary has no per-player NMP configuration or
contract field. Separate per-player runtime NMP remains outside this change.

UCI `Hash` persists across searches, positions and `ucinewgame`. Resizing
stops and joins the worker, clears the TT and search heuristics, and preserves
the position and repetition history. Invalid
values emit an `info string` and leave the previous setting in effect.
Search diagnostics include the LMR scheme, reductions, re-searches and in-check
reductions.
The fastchess wrapper accepts optional `engine_a.options` alongside player B's
options and `opening.seed` through `-srand`; omitted fields retain old behavior.

Validation commands:

```bash
make build/release-avx2/chilo build/validate/engine_tests_validate
python3 -m unittest scripts/test_search_profiles.py scripts/test_fastchess_sprt.py
./build/validate/engine_tests_validate
make selfplay-match-tests
```

Qualification on 2026-11-14 passed all engine/state-restoration tests, 21
selfplay tests and 27 profile/UCI/wrapper tests. Both presets were prepared
from clean committed source under `/tmp`, with no matches started. Both
launch modes refused seven kinds of frozen-input mutation before runner
startup. Historical result contracts and the existing NMP process were untouched.

## Fixed-depth policy comparisons

See `lmr-log-quiet.md` for the reduction formulas and historical
comparisons. Both fixed-depth tools can compare multiple settings of the same
binary. The example below replays the historical PV comparison. Set
`LMR_ENGINE` to a frozen executable that advertises `LMRPVPolicy`, with
spsa150b futility margins. Use the net from its receipt.

```bash
python3 scripts/benchmark_fixed_depth.py \
  --baseline "$LMR_ENGINE" --candidate "$LMR_ENGINE" \
  --weights ~/Tune/nmp/artifacts/chilo-g4t4-64x8.bin \
  --fen-file ~/Tune/nmp/corpora/c07-pilot1/development.fen \
  --depth 6 --runs 1 --warmups 0 --timeout 60 \
  --baseline-option LMRPVPolicy=subtract_one_before_clip \
  --candidate-option LMRPVPolicy=subtract_one_after_clip \
  --output-dir /tmp/lmr-pv-d6
```

The 100-position development file is a practical first screen; the existing
2,000-position `c07-bo1/development.fen` permits broader follow-up. Reuse the
positions for fresh measurements, not historical NMP labels or executable
contracts. Keep held-out sets reserved. Add synthetic passed-pawn/rank-boundary
fixtures separately for correctness, rather than changing the natural corpus.

For resumable multi-candidate comparisons, copy
`scripts/fixed_depth_lmr.example.json` to a fresh directory such as
`/tmp/lmr-counts/config/config.json`, replace the engine placeholders with the
frozen executable, and inspect all input paths and options. The example
compares PV exclusion, PV-before and PV-after.
Paths are relative to the config's grandparent directory unless absolute;
results live under that directory's `run/`.

```bash
python3 scripts/run_fixed_depth_node_matrix.py \
  --config /tmp/lmr-counts/config/config.json --depth 6 --workers 1 --timeout 60
# Recover this same depth/config/artifact contract:
python3 scripts/run_fixed_depth_node_matrix.py \
  --config /tmp/lmr-counts/config/config.json --depth 6 --workers 1 --timeout 60 --resume
```

Use a different run root for depth 8. Copy both the runner and
`fixed_depth_common.py` together if freezing the tools outside the repository.
The matrix accepts 1–4 workers; use 1 for sequential local diagnostics and
avoid interpreting concurrent timings as isolated engine speed.

Each root uses a fresh process/TT, a completed UCI/readiness handshake, checked
advertised option values and a watchdog. Nodes count all iterative-deepening
work through the requested completed depth. A timeout, engine error or incomplete
depth fails the comparison and retains diagnostic evidence; no root is silently
omitted. The benchmark requires a fresh output directory when one is supplied.
Both tools retain requested settings, executable/network hashes, runner identity,
ordered selected positions, per-root score type/value, move, time and counters.
Scores, depths and NPS are not added as costs.

Read aggregate total-node ratios alongside score/move disagreements, LMR
activation/re-search counters and the largest node increases. The benchmark
retains its median-over-repetitions convention; the matrix runs once per root
and compares each candidate with the first configured candidate. The JSON
outputs include per-position comparisons; they are diagnostic evidence, not
playing-strength rankings.

Matrix checkpoints use a v2 recovery contract while accepting the existing v1
configuration format with optional per-candidate `options` mappings. Changed
options, executables, weights, ordered FENs, depth, watchdog or runner code are
refused before any worker starts a search. Completed records are checksummed
and fsynced; recovery rebuilds stale checkpoints and repairs only a torn final
record. OS-owned locks prevent duplicate writers. Old checkpoints without a
verified contract must use their original frozen runner; do not retrofit an
identity or edit an old checkpoint. Frozen selfplay/SPRT runners are unaffected.

Tests: `python3 -m unittest scripts/test_search_profiles.py
scripts/test_fastchess_sprt.py scripts/test_fixed_depth_tools.py
scripts/test_run_fixed_depth_node_matrix.py` (on one command line), plus
`./build/validate/engine_tests_validate` and `make selfplay-match-tests`.

## Daily development and tool flow

1. When new work is needed, reuse a relevant experiment branch or create one
   from current `develop` with `git switch -c exp/<idea> develop`. Before
   developing on an existing branch, bring it up to current `develop`: use a
   fast-forward when possible, otherwise merge `develop` and resolve conflicts.
   Use its declared baseline profile and identify the single intended change.
2. Keep generally reusable tooling/API/diagnostic improvements in focused commits
   where practical. Integrate them promptly into `develop`; retain dependency
   order when tooling needs an engine API change. No permanent tools branch.
3. Update topic branches on demand when starting or continuing actual work, or
   when shared improvements are needed during that work. Do not propagate every
   `develop` update into inactive experiment branches. A fully integrated branch
   may remain at its last commit until related follow-up work needs it; it does
   not require ongoing maintenance. Do not rebase published or measured commits;
   preserve their identity and receipts. Worktrees may isolate simultaneous work,
   with distinct build dirs.
4. Verify relevant correctness and player isolation. A selectable implementation
   may be merged into `develop` while strength status remains provisional.
   Commit the verified work on the topic branch, then merge it into `develop`.
   Code inclusion does not automatically enable an idea in the working profile.
5. Test candidate and control with the same current framework, net, book,
   budget and runner; record all intended differences. An old tagged baseline
   profile may be materialized on newer source for a new matched comparison,
   but that binary is not the historical binary and its result is new evidence.
6. Record results and retain useful, inconclusive and parked alternatives.
   Follow [the experiment note and closeout convention](#experiment-notes-and-branch-closeout).
   When adopting a combination, freeze a new profile/checkpoint and its artifacts.

For example, after creating `exp/history-update` and committing changes, integrate reusable
commits on `develop`, merge `develop` back into the topic, then merge the
correctness-checked selectable feature into `develop`. Use normal merges for
shared history; targeted cherry-picks are appropriate for genuinely isolated
fixes, not copying whole search files. Never merge unrelated historical branch
stacks solely to recover a tool that can be ported in a focused commit.

## Experiment notes and branch closeout

Keep one Markdown note under `experiments/<idea>.md` on the experiment's topic
branch. Commit the note with the work it describes, including the baseline,
changes, run identities, results and open decisions. Update the existing note
as the experiment progresses. A committed note travels with its branch across
checkouts and worktrees.

At closeout, commit the conclusion on `develop` and link to the evidence.
Preserve receipts and compact replay evidence with the experiment or link to
the frozen run location. If the topic branch holds evidence that is unique
and worth keeping, create an immutable `evidence/<idea>` tag at the commit
that contains it and record that tag on `develop`. Once the conclusion and
evidence are reachable, the retired topic branch can be deleted. Keep recorded
source, profiles, runners and run artifacts available for reproduction.

## Combinations and interaction checks

Prefer selecting combinations in profiles once the implementations share
`develop`. No permanent integration branch per combination is needed.
A temporary combination branch is useful only while integration code is needed.
When interaction is plausible, compare:

| Configuration | Purpose |
|---|---|
| B | Current working baseline |
| B+A | Effect of idea A on this baseline |
| B+C | Effect of idea C on this baseline |
| B+A+C | Combined result and interaction |

Do not require all four for every tiny change; use them to diagnose unexpected
results or decide what to retain. Never sum reported Elo gains. Configuration,
framework and network changes can invalidate measurement compatibility even
when an individual coefficient or technique name remains unchanged.

## Periodic validation and release checkpoints

- New cloud fixed-node screens: normalized SPRT [0,5], alpha/beta .05.
- Local timed SPRTs: normalized SPRT [0,2], alpha/beta .05.
- An uninterrupted SPRT stops on an LLR boundary or at its game cap.
  A cap inside the boundaries is inconclusive. LOS and the Elo estimate
  are descriptive. With paired reporting, fastchess `DrawRatio` is the
  fraction of pairs scoring one point for each engine, including pairs
  with one win apiece. The game draw rate is drawn games divided by
  total games.
- Periodically compare a frozen combined checkpoint against the preceding
  checkpoint at a longer time control. A predeclared fixed-length timed match
  is also acceptable; record its planned game count, settings, uncertainty and
  outcome without calling it SPRT acceptance.
- Select the longer control and budget explicitly before that test; no new
  longer-control default or match launch is implied by this workflow.
- Track correctness, fixed-node screen, short timed result and longer-control
  result separately, alongside operator adoption and remaining uncertainty.
  Release checkpoints on `main` require an explicit decision, not merely a
  merged implementation or a positive screen. No automatic promotion.

## Frozen evidence and compatibility

Place new local fixed-game fastchess runs under `~/fastchess/matches` and
local fastchess SPRTs under `~/fastchess/sprt-runs`. Keep one directory per
run. An active run with absolute paths in its receipt or autosave continues
from its original location. A link in the standard directory provides access
to a legacy run at that location.

For every measurement retain the source commit, profile file/hash, resolved
compile/runtime settings, executable/network/opening hashes, time or node
budget, adjudication, seeds, SPRT/fixed-length contract and result receipt.
Keep full journals on their canonical host; transfer lightweight summaries
first when those suffice. No active-run artifacts are rebuilt in place.

Updating source or tools does not update old runs. Exact unchanged recovery
uses the frozen engine/runner and its strict fingerprints. Compatible completed
measurements may be reused only after explicit contract checks; optimizer replay
has additional runtime/state requirements. Even a tooling-only update is not
permission to rewrite a manifest, bypass validation or continue under changed
fingerprints. Create a fresh run where the contract changes.

## Search entry rule checks

The search-entry checks run in this order on the shared engine. Fifty-move
and repetition checks precede stop handling, TB, then TT, pruning and evaluation.
The search also
tracks QS repetition history and adds terminal root exits. Recursive search
retains its twofold cycle shortcut; the root requires three occurrences.
See `experiments/search-entry-order.md` and `make search-entry-tests` for the
behavior contract and regression coverage. This follow-up does not update
frozen damping/conversion evidence or adopt a profile.
