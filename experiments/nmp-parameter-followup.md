# NMP parameter follow-up — 2026-11-14

Status (2026-11-16): historical bootstrap SPRT finished game-cap inconclusive;
final and interim evidence retained; current
framework parameter support implemented. No candidate is adopted and no new
match is launched by this work.

## Scope and hypothesis

Retain the existing gated/dynamic NMP formula in `search_nmp.h`, with the three
parameters `[eval_offset, eval_depth_multiplier, reduction_base]`. The fixed
beta floor is -2000 and the reduction divisors are 4 and 512. No alternate
shapes, runtime NMP options or per-player selfplay NMP are introduced.

The historical bootstrap candidate is `[-100,21,4]`; the remaining BO candidate
is `[-51,5,4]`. Their development/held-out node-efficiency results and reversed
rankings are in `../nmp-fixed-depth.md`. Those are separate from game strength.

## Completed historical test

Canonical run: `~/fastchess/sprt-runs/nmpboot-vs-nmpctl-g4t4`.
Console: `~/fastchess/logs/nmpboot-g4t4.log`. Recovery config/launcher:
`~/Tune/nmp/configs/sprt-nmpboot.json` and `start-sprt-nmpboot.sh`.
The run finished at its 52,000-game cap without reaching either SPRT boundary.

Both sides use c07 futility `[19,68,134,204,249]`, linear RFP 100/6,
legacy LMR and g4t4, at 6+0.1 with concurrency 2. Only NMP differs.
Normalized SPRT [0,2], alpha/beta .05, maximum 52,000 games.

[Interim snapshot](evidence/nmp-bootstrap-interim-20261114/summary.json)
retains copied autosave, wrapper metadata, config, control receipt and the console
report, with hashes and verification limits. At 30,280 games / 15,140 pairs:

| Statistic | Interim value |
|---|---:|
| Wins / losses / draws | 9,317 / 9,038 / 11,925 |
| Ordinary Elo (fastchess reported interval) | +3.20 +/- 2.93 |
| Normalized Elo | +4.27 +/- 3.91 |
| LLR / boundaries | 1.64 / [-2.94, 2.94] |
| Pentanomial bins | [1206, 3468, 5590, 3593, 1283] |

The copied state is internally consistent and matches this console report.
Control and network hashes match the historical control receipt. The candidate's
current executable hash is retained; the snapshot does not reconstruct its build
or replay the full live PGN. Original journals, executables and recovery files
are untouched. This snapshot is neither a final result nor H1 acceptance.

### Final closeout — recorded 2026-11-16

[Final evidence](evidence/nmp-bootstrap-final-20261116/summary.json) preserves
the terminal report, final autosave and wrapper metadata with SHA-256 checksums.
The earlier interim record remains unchanged.

| Statistic | Final value |
|---|---:|
| Games / complete pairs | 52,000 / 26,000 |
| Wins / losses / draws | 15,952 / 15,515 / 20,533 |
| Ordinary Elo (fastchess reported interval) | +2.92 +/- 2.24 |
| Normalized Elo | +3.90 +/- 2.99 |
| LLR / boundaries | 2.49 / [-2.94, 2.94] |
| Pentanomial bins | [2069, 5994, 9562, 6181, 2194] |

**Game-cap inconclusive; neither H0 nor H1 accepted.** All 52,000 PGN result
headers agree with final autosave and console W/L/D totals. Autosave pair bins
match the console and total 26,000 pairs. Candidate, control, net and book hashes
match the retained interim identities. Moves were not replayed; Elo, intervals
and LLR are fastchess-reported values, not independently recomputed here.
Original PGN, logs, binaries and recovery files remain at their canonical paths.

The positive estimate is encouraging but does not adopt the candidate or
establish strength on the newer log-LMR/RFP-off framework.

## Current-framework comparison

The original current-framework comparison was specified on `search-01-logquiet`:
conservative log quiet LMR,
spsa150b `[0,40,158,488,754]`, legacy NMP, RFP off and the same frozen g4t4.
The historical +3 Elo does not establish an NMP gain on this newer basis.

Profiles `profiles/exp-nmp-bootstrap.json` and `profiles/exp-nmp-bo.json` each
change only NMP relative to that baseline. They carry the historical tuple names,
but are **fresh current-framework experiments**, not relabeled historical tests.
`source_ref` records baseline provenance; preparation builds both sides from
the current clean committed checkout. Receipts freeze actual profile hashes,
source/build identities and all effective NMP constants.

The next independently scoped parameter candidate is BO `[-51,5,4]` against
legacy NMP on this basis. The bootstrap profile is also available for a matched
current-framework retest if selected. Comparing BO directly against bootstrap
would answer a different question and requires an explicit opponent choice.
For a new comparison on the adopted `search-02-pv-before` baseline, make fresh
profiles with PV-before on both sides and vary only the NMP tuple.

`../search-experiments.md` documents timed preparation, verification, start and
resume. A proposed comparable test uses 6+0.1, concurrency 2, normalized [0,2],
alpha/beta .05, fresh opening seed 20261115 and a 23,535-pair cap (47,070 games).
The existing unique book contains 23,535 entries; preparation refuses the old
26,000-pair cap rather than repeating entries. This changes only the proposed
fresh test, not the completed historical test. These settings
can be reviewed independently of the profile; no test is implicitly scheduled.

Preparation now validates all three integers, rejects arbitrary overrides and
alternate shapes, compiles distinct tuple binaries, checks their reported NMP
constants and nonzero NMP attempts, and freezes runnable configs/receipts. Cloud
fixed-node requests fail explicitly because selfplay lacks per-player NMP.
Existing fixed-depth tooling can compare these separately compiled UCI engines
without any new measurement being required here.

Code availability and historical evidence do not authorize profile adoption.
Any later adoption needs an explicit decision, a new profile ID/checkpoint and
an update to the working-baseline notes. Preserve the two initial baseline tags,
historical branches and existing frozen cloud/local test contracts.

## Verification and preparation handoff

[Qualification receipt](evidence/nmp-parameter-qualification-20261114.json)
records the committed sources, build identities, artifact hashes and short
qualification statistics. Both known tuples were built and qualified with their
exact compiled constants and nonzero NMP attempts. The BO tuple and legacy
control were materialized together from source `5b89638` with the settings above;
their frozen fastchess command passed wrapper dry-run.

All 34 profile/UCI/fastchess-wrapper tests passed. Full engine regression suites,
including perft and expensive state-restoration validation, passed for both the
ordinary build and the gated BO build with spsa150b margins. The latter exposed a
test assertion that assumed ordinary futility defaults; it now checks explicit
compile settings while retaining literal default-regression checks in ordinary
builds. No search algorithm was changed to make the tests pass.

Unchanged frozen inputs verified after later test-source changes. Nine classes
of mutation (profiles, config, net, book, either engine, wrapper and fastchess)
were refused before both start and resume, without creating a run directory.
Dry-run created no output directory or compiled artifacts.

The disposable preparation is
`build/prepared/nmp-bo-current-20261114/`; its `COMMANDS.txt`, receipt and
qualification logs are available for review. It is a verification artifact under
the build tree, subject to `make clean`. **Before playing games, prepare a fresh
directory outside `build/`**, for example under `~/Tune/nmp/`, with the supported
preparation command and a reviewed contract. Absolute frozen paths prohibit
simply moving this directory. No new match was started, uploaded or scheduled.
