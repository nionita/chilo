---
name: chilo-search-experiment
description: Manage the lifecycle of Chilo search experiments, from a new selectable idea and bounded local diagnostics through frozen match preparation, result closeout and baseline decisions. Use when developing alongside long-running tests or carrying an experiment between sessions; specialist calculations and transfers have their own skills.
---

# Chilo search experiment

Keep local development moving while long strength tests retain their exact
contracts. Read `AGENTS.md` and `search-experiments.md` first. In the usual
workspace these are under `/home/nicu/Sources/chilo`. On an older experiment
checkout, read the versions on `develop` for the current workflow and adopted
baseline. Use the experiment source and receipts for the settings it actually
ran.

Work on the requested lifecycle stage. Use [the experiment note](assets/experiment-note.md)
when starting an idea or handing it over; adapt an existing note rather than
creating a second ledger. Record only facts needed to reproduce the comparison
and make the next decision. Mark unknown capabilities and results explicitly.

## Begin or continue an idea

- Inspect checkout cleanliness, branch/worktree and recent commits. Identify the
  actual working profile and its hash, the proposed single change, and the
  evidence needed. A branch name or ordinary engine build does not select a profile.
- For fresh work, use a short-lived `exp/<idea>` from current `develop`, with a
  separate worktree when useful. Check an existing topic branch's ancestry before
  continuing it. Preserve historical branches and measured history.
- Identify active runs relevant to the work, their frozen artifacts and recovery
  commands. Read receipts/configs and check for duplicate processes before any
  requested resume. Avoid broad artifact audits unrelated to the change.
- Check whether an older run's recovery command still depends on live repository
  code. Retain a verified compatible copy before changing that dependency; do not
  rewrite its fingerprinted state to accept a new wrapper. Changes to `develop`
  must not prevent unchanged old runs from recovering.

## Check capabilities before choosing the comparison

Trace requested settings through profile validation, compile flags, engine API,
  UCI options, runner selection and receipts, as applicable. Verify actual source
  and tests: a profile field or advertised option alone does not establish support.

Distinguish a tooling gap from an experimental result. Implement missing support
in a focused change, including validation and faithful configuration/receipt
generation, before claiming a runnable comparison. Reject unsupported settings.
For compile-time settings, separately built UCI engines may work with fastchess
while a single-binary selfplay runner needs per-player runtime selection. Check
that distinction explicitly for NMP; inspect current code rather than retaining
a permanent list of missing features here. Never substitute legacy settings to
make a preparation pass. Implement the route needed by the requested comparison;
other routes can remain documented gaps.

## Implement, screen and integrate

- Keep new behaviour selectable and preserve existing defaults unless their
  change is requested. Compare control and candidate on the same current engine
  framework with every other profile setting explicit. Do not replace whole
  search files from historical branches to recover one idea.
- Run correctness checks appropriate to the engine change, including perft and
  full-state restoration where relevant, plus meaningful option/runner checks.
  Verify the selected behaviour actually executes, using diagnostics or focused
  fixtures when needed.
- Use the existing fixed-depth tools for requested node/counting screens. Pin
  engine/net/options, ordered roots, completed depth and reset/reuse regime.
  Keep natural-corpus measurements separate from synthetic eligibility fixtures
  and preserve held-out data for its intended role. Do not silently drop failed,
  expensive or incomplete positions.
- While another local match runs, respect the agreed CPU budget. For sequential
  low-impact screening, use one engine at a time and low priority supported by
  the host. Do not interpret shared-host timing as isolated speed; when timing
  is excluded, report nodes, completed depths and search statistics.
- Begin with independent changes. Test combinations when motivated by the
  separate evidence or the user's request. Node savings and move agreement guide
  exploration; they do not establish playing strength.
- Commit reusable tooling and correctness-checked selectable implementations in
  focused commits and integrate into `develop` according to current repo policy.
  Code integration does not adopt a profile or imply strength acceptance.

## Prepare and hand off a strength test

Commit source and tool changes before preparing a match. For a controlled
Chilo comparison, use the same committed framework for both sides when it
supports the variable under test. For an external opponent, freeze the exact
external binary and record its supported settings alongside Chilo's.
Qualify the resolved options and freeze the profiles, runner, executables,
network, book and build identities needed for recovery. Record the seed,
time or node budget, game concurrency, engine thread settings when exposed,
adjudication, stopping rule and cap.

Place new local fixed-game fastchess runs under `~/fastchess/matches`
and local fastchess SPRTs under `~/fastchess/sprt-runs`. Give each run its
own directory with a receipt, log, PGN and autosave. An active run with
absolute paths continues from its original directory. For a background
launch, confirm that the detached process started the expected games and
give the operator a progress command.

Verify frozen inputs before both start and resume. Preserve old directories and
artifacts; changed inputs require a fresh preparation. Distinguish machine-local
preparation from a relocatable cloud package and qualify the destination setup.
Report concrete verification/start/resume commands and any unresolved gap.
Preparation alone does not authorize games, uploads, cloud work or scheduling;
execute those actions only within the user's actual request and existing authorization.

Use the available specialist skill when its operation is needed:

- `chilo-search-estimates`: depth growth, branching, expected stopping length or runtime.
- `chilo-futility-package`: applicable frozen remote packaging; inspect its scope
  before using it for a general search match.
- `chilo-ftp-transfer`: authorized package/result transfers.
- `chilo-selfplay-bo-preparation`: compatible game-outcome BO evidence collection
  and fresh BO preparation.
- `chilo-futility-analysis`: futility-proxy results, within its corpus and contract boundaries.

These skills do not replace match-result closeout or establish adoption.

## Close results and decide the next baseline

Verify the run identity, completed pairs, stopping reason and integrity from the
saved evidence. Record score/Elo with its scale and uncertainty, LLR/bounds when
applicable, crashes/incomplete work, and the exact budget/control. A cap without
a boundary decision remains inconclusive. Preserve journals, final summaries,
receipts and the recovery artifacts; a compact report can link to canonical data.

State which baseline and framework the result addresses. In particular, an old
NMP result on a c07/RFP-enabled framework does not establish its value on a newer
log-LMR/RFP-off baseline. Propose a fresh matched comparison where needed.

Baseline adoption is an explicit operator decision, separate from integration
and from release selection. On adoption create a new profile ID and immutable
checkpoint/tag under current repo conventions; retain old profiles and tags.
Update the matching default build settings on `develop` and verify the plain
build against the adopted profile. Update the baseline notes and each active
experiment's next comparison. Existing runs retain their original basis and
evidence. Where interaction matters, compare B, B+A, B+C and B+A+C rather
than adding Elo gains.
Keep periodic longer-control validation in view without launching it implicitly.

Finish with what changed, what was verified, the evidence/preparation paths, and
the next unresolved decision. Keep implementation readiness, local diagnostic
findings, fixed-node results and timed-strength evidence distinguishable.
