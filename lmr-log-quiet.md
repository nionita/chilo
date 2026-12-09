# Logarithmic quiet-move LMR experiment

The commands and policy selections below record the original experiments.
Current builds use logarithmic quiet LMR with PV-before, 0.40 / 5 remaining-depth
scaling, and all passed pawn moves protected. See the
[depth-scaling adoption record](experiments/lmr-depth-scaling.md#adoption).
Use the frozen binaries for comparisons involving a retired policy.

This record describes the defaults in effect during the experiments below.
See `search-experiments.md` for the current `develop` defaults.

Branch: `lmr-log-quiet`, based on the current NMP tools, with legacy NMP
and RFP off. Legacy LMR remains the default; this experiment changes no
normal engine defaults. The first cloud fixed-node screen accepted H1 on
2026-11-14; timed strength validation remains pending.

## Adoption as a working baseline — 2026-11-14

The operator adopted this LMR as the provisional starting point for further
search experiments, without claiming timed or longer-control acceptance.
The initial working profile was `search-01-logquiet`; `search-00-legacy` retains the
preceding reference. See `search-experiments.md`, `AGENTS.md` and the profile
specifications in `experiments/profiles/` for shared-tool integration,
combinations, checkpoint validation and immutable source/profile references.
Source defaults remain legacy LMR; applying the working profile is explicit.

## Frozen first comparison

Both players: spsa150b futility `[0,40,158,488,754]` at depths 1–5,
RFP disabled, legacy NMP, explicit frozen g4t4 network. Match-mode margin
arrays start at depth 1: the leading zero is intentional.
`lmr_scheme` selects `legacy` or `log_quiet` per player in
`SearchParameters` and the match JSON. Omission means `legacy`.

Use the historical checkout’s `scripts/selfplay_match_lmr.example.json` for this comparison.
For future runs it now proposes 120k nodes/move and 15,000 pairs with SPRT [0,5],
not an authorization to launch a match. Check artifact paths/hashes and freeze
an executable, net, book, config and source receipt before cloud work. Use a
fresh run directory; never resume a historical match with a changed executable.
The effective match contract records each player's LMR scheme and rejects a
changed selection on resume. The default build retains legacy NMP; do not
compile this comparison with `CHILO_NMP_GATED_DYNAMIC=1`.

## Exact log_quiet rules

At each ordered legal-move list, `w` starts at zero for the first quiet move.
Quiet means no capture or promotion, including castling. All quiet moves
advance the counter, including passed-pawn moves, checks, and moves skipped
by ordinary futility. Captures and promotions do not advance it.

The integer table in `search_lmr.h` stores
`r = round(5.5 * ln(1 + w/25))`, rounding positive halves upward. The normal
child depth is `d = parentDepth - 1`; reduced child depth is `max(1, d-r)`.
There is no logarithm or floating-point computation in search.

Under the original/default policies, do not reduce at root, in PV nodes, at parent depth <= 2, on the first
ordered legal move, on captures/promotions, on passed-pawn moves, or on
moves giving check. Passed status is measured in the parent position:
no enemy pawn ahead on the same or adjacent files, without a rank threshold.
Quiet check evasions may be reduced, except the first legal move. The
zero-based quiet index and the legal-move index are separate counters.

A reduced null-window search that beats alpha is re-searched at full child
depth, as in legacy LMR. Existing PVS full-window re-search remains unchanged.
Per-move match journals record reduction, re-search and in-check reduction
counts for both players, alongside nodes and completed depth.

## Variations to retain for later

The first experiment allows reductions while in check and exempts moves that
give check. Later, separately scoped variants may exempt check evasions or
allow quiet checking moves to be reduced. Rounding and formula coefficients
are also frozen for the first comparison. Do not mix these variants' labels.

## Earlier experiments and interpretation

`d20638f` (`lmr-sf-like-depth-check`) used a different depth-dependent step
table and a quiet counter. `fc21ef9` separately changed quiet-history updates.
Neither change is imported here. Legacy LMR retains its original legal-move
index and check exclusions; only the new scheme uses the quiet counter.

Fixed-node match outcomes screen behaviour under equal node budgets. They do
not establish timed playing strength or remove the need for a later timed
SPRT. Retain complete paired-game evidence and the frozen measurement contract.

## Local validation

Release and `CHESS_VALIDATE_STATE` engine regression suites passed, including
all 256 precomputed rounding entries, eligibility/depth-floor/passed-pawn
checks, real log-scheme search, legacy default/explicit agreement across
isolated contexts, and position/hash restoration. C++ match statistics,
context and referee tests passed; all 21 Python match tests passed, including
per-player LMR selection, invalid settings and changed-scheme resume refusal.
Validation perft: start position depth 4 = 197281; Kiwipete depth 3 = 97862.
These short synthetic tests are implementation checks, not strength evidence.


## Cloud fixed-node result — 2026-11-14

The first matched screen accepted **H1** for `log_quiet` versus legacy LMR
at 120,000 nodes per move. It stopped at 6,755 pairs (13,510 games), before
the packaged 15,000-pair cap. This frozen run retained normalized SPRT
**[0,2]**, alpha/beta .05. The later policy of [0,5] for new cloud fixed-node
screens was not applied retroactively; local timed SPRTs retain [0,2].

| Metric | Result |
|---|---:|
| Elo +/- 95% error | +11.09 +/- 4.58 |
| Normalized Elo +/- 95% error | +14.19 +/- 5.86 |
| LLR / upper boundary | 2.94794 / 2.94444 |
| Wins / draws / losses | 4,603 / 4,735 / 4,172 |
| Score / draw rate | 51.595% / 35.048% |
| Pentanomial | [589,1403,2503,1508,752] |
| Total nodes | 157,451,059,624 |
| Summed measured game time | 47.21 hours |

Both sides used spsa150b margins, RFP off, legacy NMP and the identical
frozen g4t4 network. Source was `0323a35107d983b03e61130e8888ae48ec4dc572`;
static Linux AVX2 executable SHA-256:
`3f1061bf1e97b7b48760dc8806092f334857980a93496a8ec8f55a652a3d9f8b`.
The package configuration, executable/net/book identities and source receipt
match the frozen local package. Contract and opening-schedule checksums,
summary arithmetic and terminal log agree; all reported statistical fields
were recomputed from the reported counts with the frozen implementation.

Result archive `~/Tune/futility/lmr-logquiet-15k-120k-results-20261114T073806Z.tgz`
was retrieved from FTP and matched the supplied cloud SHA-256:
`b281cd0aeca30b31cf765d5567dbad08cac0e5919149ec9337e9e4840c69da42`.
Extracted summaries and verification receipt are retained under
`~/Tune/futility/validation/evaluations/selfplay/lmr-logquiet-120k-cloud/`.
This is a lightweight summary verification, not a replay or full evidence
backup: `run/games.jsonl` remains on the cloud and must be retained. The
bundle contains no aggregate per-move reduction/re-search diagnostics.

The result supports proceeding to a one-variable timed comparison under the
same spsa150b/RFP-off/legacy-NMP/g4t4 basis. It establishes an accepted
fixed-node result, not a timed strength improvement. Legacy LMR remains the
default; no timed match or follow-up experiment was launched during analysis.

## Independent PV and passed-pawn policies — 2026-11-14

`log_quiet` now accepts two independent settings. Omission preserves the
original log scheme; normal builds still default to legacy LMR. Legacy LMR
ignores the additional policies. Root moves and the first ordered legal move
remain unreduced in every combination. Both eligibility and the first-move
search branch enforce the latter invariant, including at PV nodes.

| Profile/API/selfplay setting | Values | Default |
|---|---|---|
| `lmr_passed_pawn_policy` | `exclude_all`, `exclude_rank_6_7` | `exclude_all` |
| `lmr_pv_policy` | `exclude`, `subtract_one_before_clip`, `subtract_one_after_clip` | `exclude` |

For `exclude_rank_6_7`, passed status is still checked before making the move.
Protect landings on relative ranks 6/7 (White board ranks 6/7; Black ranks 3/2).
Earlier quiet passed-pawn advances become eligible. Captures, promotions and
moves giving check remain excluded. Quiet check evasions remain eligible.

For parent depth `d`, nominal table reduction `R`, and cap `C=d-2`, non-PV
reduction is `min(R,C)`. PV-before uses `min(max(0,R-1),C)`; PV-after uses
`max(0,min(R,C)-1)`. PV-after searches exactly one ply deeper whenever the
corresponding non-PV move reduces; PV-before can reach child depth 1 when
clipping saturates. Neither policy reduces the first ordered legal move.
Alpha-triggered full-depth retries and subsequent PVS searches are unchanged.

The UCI options are `LMRPassedPawnPolicy` and `LMRPVPolicy`, with the values
above. They persist like `LMR`; an actual change joins any search, clears
TT/heuristics, and preserves position/repetition history. Invalid values leave
the selection unchanged. Choose `LMR=log_quiet` to activate these policies.

Three separate single-change profiles are available: `exp-lmr-passed-rank67`,
`exp-lmr-pv-before-clip`, and `exp-lmr-pv-after-clip`. PV-before has the accepted
fixed-node result recorded below; the other policies gain no strength evidence
from that comparison. Each changes one policy
relative to `search-01-logquiet`. All six combinations are expressible; no
combined profile is adopted or automatically measured. Original tagged profiles
and frozen runs retain their original settings and hashes.

Diagnostics now include `lmr_pv_reductions`, `lmr_pv_researches`,
`lmr_passed_pawn_reductions`, `lmr_passed_pawn_researches`, and
`lmr_pv_clip_limited`. The last counts eligible, actually visited PV moves where
the nominal table reduction exceeds `d-2`, even if the selected adjustment
eliminates the reduction. These are actual-search diagnostics, not hypothetical
counts of alternative policies on a baseline tree.

See the fixed-depth workflow in `search-experiments.md` for separate local
comparisons. Correctness/activation tests establish implementation behavior;
node savings do not establish playing strength. No corpus experiment or SPRT
was launched while implementing these options.


## PV-before cloud fixed-node result — 2026-11-15

`exp-lmr-pv-before-clip` accepted **H1** against `search-01-logquiet` at
120,000 nodes/move, one worker, normalized SPRT **[0,5]**, alpha/beta .05.
It stopped after 2,203 paired openings (4,406 games), before the 15,000-pair
cap. Opening seed was 20261114, with 23,535 unique openings available.

| Metric | Candidate versus control |
|---|---:|
| Elo +/- 95% error | +14.68 +/- 8.01 |
| Normalized Elo +/- 95% error | +18.82 +/- 10.26 |
| LLR / upper boundary | 2.970496 / 2.944439 |
| Wins / draws / losses | 1,535 / 1,522 / 1,349 |
| Score / draw rate | 52.111% / 34.544% |
| Pentanomial | [180,469,783,527,244] |
| Total nodes | 50,945,840,883 |
| Summed measured game time | 14.90 hours |

The only search-setting difference was candidate PV policy
`subtract_one_before_clip` versus control `exclude`. Both sides retained
logarithmic LMR, `exclude_all` passed-pawn protection, spsa150b futility,
legacy NMP, RFP off and frozen g4t4. Adjudication retained resign 3/600,
draw from move 34 over 8 moves/20 cp and a maximum 200 moves.

Reported search diagnostics confirm activation:

| Diagnostic | PV-before | Control |
|---|---:|---:|
| PV reductions | 597,644,967 | 0 |
| PV full-depth retries | 11,012,746 | 0 |
| PV retry fraction | 1.843% | n/a |
| All LMR reductions | 3,802,723,107 | 3,186,562,200 |
| All LMR retries | 37,401,138 | 26,316,827 |
| Mean completed depth | 10.126 | 9.794 |
| P10 / median / P90 completed depth | 8 / 9 / 13 | 7 / 9 / 13 |

Passed-pawn reduction/retry counters remained zero for both sides, as expected.
The candidate recorded 383,685,723 PV clipping-limited opportunities; the
control recorded zero. Each side used about 25.47 billion nodes. These are
aggregates from each player's own visited positions, not paired-position depth
measurements. A deeper nominal tree and these retry rates do not independently
establish playing strength or quantify a timed speed advantage.

Tested source: `ba74f0d7ce6601bdbc8fd3a0d7b3fb31e1a9bf8a`; frozen static Linux
AVX2 executable SHA-256:
`7a8f592e6eaf7db2daaf256823547cdc071d56d7ffcccb63abcf0be10a321954`.
The returned package/config/profiles matched the sent originals, and the
executable/net/book identities, setup/run receipts, contract and opening-order
checksums, result arithmetic and terminal log agreed. All statistical fields
were independently recomputed from the reported counts with the hash-matched
statistics implementation. Diagnostic totals, histogram quantiles/means and
counter invariants were checked against the returned summaries.

The verified archive is
`~/Tune/futility/lmr-pv-before-120k-results-20261115T081523Z.tgz`, SHA-256:
`23fa3f388337d730142280877c4728dbcae7c3621da67c447f207277705ae0e4`.
Returned summaries and verification receipt are retained under
`~/Tune/futility/validation/evaluations/selfplay/lmr-pv-before-120k-cloud/`.
This is a summary closeout, not a full journal backup or game replay. The raw
journal remains at
`/home/ubuntu/lmr-pv-before-15k-120k-linux-20261114/run/games.jsonl` and must
be retained with its frozen artifacts. Diagnostic aggregates were not rebuilt
from raw moves locally.

**No baseline adoption:** `search-01-logquiet` remains the working baseline.
This comparison supports PV-before on that basis at 120k nodes; timed and
higher-budget strength remain unvalidated. The +14.68 estimate is not additive
with the earlier log-LMR-versus-legacy estimate. A higher-node-budget or timed
follow-up, its budget and length require a separate decision; none was launched.
The original frozen candidate profile hash was
`15b5d828a76446a3ef1acd2772ed44c831ea4416e3bdce437a650962689077f2`;
subsequent evidence-metadata updates do not alter that saved profile or run.

## Prepared 480k-node budget follow-up — 2026-11-15

The operator selected the next comparison: the same PV-before versus
`search-01-logquiet` test at **480,000 nodes/move**, one worker, normalized
SPRT **[0,5]**, alpha/beta .05, capped at **2,000 pairs / 4,000 games**, with
fresh random opening seed **20261115**. Other search and adjudication settings
are identical to the completed 120k comparison. Either SPRT boundary can stop
the run early; reaching the cap without a decision remains inconclusive.

To isolate the budget change, this package reuses the exact successful 120k
executable from source `ba74f0d7ce6601bdbc8fd3a0d7b3fb31e1a9bf8a`, rather than
rebuilding on newer source. Its SHA-256 remains
`7a8f592e6eaf7db2daaf256823547cdc071d56d7ffcccb63abcf0be10a321954`.
The unchanged frozen profile copies accompany the new configuration. The
preparation checkout was `e9e3439`; the manifest distinguishes that revision
from the executable source. No baseline or source-default change is implied.

Minimal package and local provenance:
`~/Tune/futility/lmr-pv-before-2k-480k-linux-20261115.tgz` (10,674 bytes), SHA-256:
`9d11732c25243a998215d27c26755fa25a9500df715499bb111e41c80ee6121f`.
The adjacent package directory, `.qualification.json` and `.package.py` retain
the exact payload, qualification and generation recipe. The payload contains
new configuration/verification/launch/collection files and profile copies;
it does not retransmit the executable, network, book, source archive or journals.

Cloud dependencies must remain at their existing verified sibling locations:
`/home/ubuntu/lmr-pv-before-15k-120k-linux-20261114` supplies the executable and
original manifest; `/home/ubuntu/lmr-logquiet-15k-120k-linux` supplies the g4t4
network and opening book. Setup/start/resume verify those dependencies by hash.
The source archive remains in the former package for audit/recovery.

Fresh extraction and full `--validate-only` setup passed without creating
`run/` or playing games. Staged Python entrypoints imported successfully;
changed configuration, missing executable, new-start on an existing directory,
and resume without a manifest were rejected. This is preparation qualification,
not new strength evidence. The README gives separate extraction, setup, start,
resume and collection commands. Results/diagnostics are collected under
`/tmp/lmr-pv-before-480k-results-TIMESTAMP.tgz`; retain full journals on cloud.
The roughly 54-hour planning estimate for all 4,000 games assumes linear node
scaling and similar game lengths/throughput; it is not a deadline or acceptance
prediction. Preparation and delivery do not launch the match.
Uploaded to FTP `/PUBLIC/transf/lmr-pv-before-2k-480k-linux-20261115.tgz`;
one download-back matched the source archive SHA-256 exactly. No remote file
was overwritten and no match was launched.


## PV-before 480k-node result — 2026-11-17

The frozen budget follow-up accepted **H1** at 480,000 nodes/move after
1,240 pairs / 2,480 games, before its 2,000-pair cap. Normalized SPRT [0,5],
alpha/beta .05; LLR **2.961937** exceeded **2.944439**.

| Metric | Result |
|---|---:|
| Elo +/- 95% error | +23.01 +/- 10.02 |
| Normalized Elo +/- 95% error | +31.51 +/- 13.67 |
| Wins / draws / losses | 790 / 1,064 / 626 |
| Score / draw rate | 53.306% / 42.903% |
| Pentanomial | [69,258,476,314,123] |
| Total nodes | 121,237,378,824 |
| Summed game time | 39.35 hours |

The exact 120k executable and profiles were reused: only PV policy differs
between players; spsa150b, legacy NMP, RFP off, passed-pawn exclusion and g4t4
remain matched. Source is ba74f0d7ce6601bdbc8fd3a0d7b3fb31e1a9bf8a.
Candidate PV reductions totaled 1,135,087,749 versus zero for control. Mean
completed depths were 12.537 versus 12.146 on each side's own visited positions.
These depth aggregates are descriptive, not paired-position measurements.

The positive PV-before screen survives the fourfold node budget. The estimates
+14.68 +/- 8.01 at 120k and +23.01 +/- 10.02 at 480k do not establish that its
advantage increases with budget. Do not pool their labels or infer timed strength.
No new baseline is adopted and no further test was launched.

Archive: `~/Tune/futility/lmr-pv-before-480k-results-20261117T012012Z.tgz`;
SHA-256 `d213139930a014b4a0236c2c83cc11ac9d0aec009ea112c55721ccbf48f0bec0`.
Summaries and verification receipt:
`~/Tune/futility/validation/evaluations/selfplay/lmr-pv-before-480k-cloud/`.
The source hash, original package/config/profiles, contract and schedule hashes,
artifact receipt identities, terminal log, summary arithmetic and diagnostic
totals were checked. This is summary verification, not a full journal backup
or replay. Retain the raw journal and all frozen dependencies on the cloud.

## PV-before timed SPRT and baseline adoption — 2026-11-18

PV-before accepted **H1** against `search-01-logquiet` at **10+0.1** after
4,124 color reversed pairs (8,248 games) in 28:07:54. The local fastchess
run used two workers, seed 20261117, a 15,000-pair cap, and normalized SPRT
[0,2] with alpha/beta .05. Both players used the same binary from source
`f4374cc4bb060f178fa7649fb107f75819a68c7c`. Only the PV policy differed.

| Metric | Result |
|---|---:|
| Elo +/- 95% error | +17.50 +/- 5.80 |
| Normalized Elo +/- 95% error | +22.67 +/- 7.50 |
| Wins / draws / losses | 2,687 / 3,289 / 2,272 |
| Score | 52.52% |
| Pentanomial | [309, 879, 1484, 992, 460] |
| LLR / H1 boundary | 2.95 / 2.94444 |

Frozen evidence is in `~/Tune/futility/lmr-pv-before-timed-10+0.1-15k-20261117/`.
The preparation hashes verified. The PGN headers give 4,124 complete rounds
with swapped colors and matching FENs, and the counts agree with the saved
state and terminal report. Elo and LLR are fastchess values. The separately
interrupted `-run01` tournament ran briefly while the original was active.
The original continued and its results use only its own PGN and state.

| Evidence file | SHA-256 |
|---|---|
| `preparation.json` | `b9e115fd0f0effc58ac55a3998ffa9e9ed7171fcedc2d7e37efca5a79cafc97e` |
| `run/games.pgn` | `01db884ea9f474a14157ae73aa986f9c2b2be0fe7e853ec04f9341c7630caf7f` |
| `run/fastchess_state.json` | `fe97d13bc0a5d710252b6c93547e51f4be897f2af41d2da598135cc1b552063c` |
| `launcher.log` | `01cb68e6f1b00b530692b0d9258fc2db1247667308ae642eda9f2b6` |

The operator adopted the tested settings as `search-02-pv-before`. See
`experiments/profiles/search-02-pv-before.json` and
`baseline/search-02-pv-before`. Longer time controls remain to be measured.

### PV-after versus PV-before at 480k nodes

The December 1 cloud SPRT reached its 12,000-game cap at 49.90% for
PV-after (−0.69 ±4.61 Elo, LLR −1.708 inside ±2.944). Both policies
reached median completed depth 12. The result was inconclusive and
`develop` uses PV-before exclusively. The closeout and evidence are
preserved at `evidence/lmr-pv-after-480k-20261201` (`5a164c3`).
