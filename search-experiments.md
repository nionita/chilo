# Search experiment branches, profiles and checkpoints

Adopted 2026-11-14. This is the current workflow; `AGENTS.md` contains the
agent-facing rules. Historical experiments retain their original settings and
conclusions. No engine defaults change as part of adopting this workflow.

## Working baseline and evidence

Use `search-01-logquiet` as the provisional basis for further search experiments:
logarithmic quiet-move LMR, spsa150b futility, legacy NMP, RFP off and frozen
g4t4. Preserve `search-00-legacy` as the preceding LMR reference. The operator
may advance the working baseline on promising screening evidence without
waiting for a timed SPRT on every individual change.

This decision concerns the experimental starting point. The LMR cloud screen
accepted H1 at fixed 120k nodes/move (+11.09 +/- 4.58 Elo, 13,510 games);
timed and longer-control strength remain unvalidated. See `lmr-log-quiet.md`.
The ongoing NMP test has a different c07/RFP-enabled basis; it does not change
these profiles, and its artifacts must remain frozen.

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
| `exp/lmr-check-policy` | Initial topic pointer for possible LMR eligibility variations |
| `exp/history-update` | Initial topic pointer for a separately scoped history idea |
| `exp/nmp-variation` | Initial topic pointer for a new NMP idea on the adopted baseline |
| `baseline/search-00-legacy` | Immutable source snapshot; select `search-00-legacy.json` |
| `baseline/search-01-logquiet` | Immutable source snapshot; select `search-01-logquiet.json` |
| `evidence/lmr-logquiet-cloud-20261114` | Evidence-recording commit `80af48b`, before workflow adoption |

The topic branches initially point to the same integration commit as `develop`.
They contain no new experimental implementation. Begin one when its actual
idea is specified; create further `exp/<idea>` branches only as needed. Existing
`lmr-log-quiet`, `nmp-fixed-depth-bo`, RFP and historical branches stay intact.
Creating these topic pointers does not schedule experiments.

The two baseline tags deliberately identify the same code: that code supports
both LMR schemes. A tag must always be accompanied by the named profile. Tags
are not moved to follow future tooling or source changes. The evidence tag
points to the original result notes; it is not a timed-strength acceptance tag.

## Explicit profiles

`experiments/profiles/search-00-legacy.json` and `search-01-logquiet.json` are
committed, declarative specifications, not configs accepted by existing runners.
Their search settings differ only in LMR selection. Margin arrays list depths
1–5: the leading zero in `[0,40,158,488,754]` is intentional, not a depth-zero
placeholder. The frozen network is selected by SHA-256, not a mutable alias.

Source defaults still use legacy LMR and ordinary default futility margins.
Selecting the working profile must explicitly apply all of its parameters.
`SearchLimits.parameters` and per-player selfplay match JSON already support
LMR/futility/RFP selection. Gated/dynamic NMP remains compile-time selectable.
General profile materialization and UCI LMR selection are pending work; do not
claim these declarations alone configure a normal UCI build. Reuse existing
variant tools where appropriate rather than inventing parallel build systems.

A future materializer should resolve a profile into actual build flags/runtime
parameters and a runnable match config, verify artifacts, and record the
resolved settings and profile hash. It must reject unsupported settings rather
than silently fall back to source defaults. Profile definitions do not own a
single time control, opening seed or test budget: each measurement records those
separately. New baseline choices get new IDs/tags; do not edit a tagged profile
in place or change an already fingerprinted run.

## Daily development and tool flow

1. Start an idea from current `develop` with `git switch -c exp/<idea> develop`.
   Use its declared baseline profile and identify the single intended change.
2. Keep generally reusable tooling/API/diagnostic improvements in focused commits
   where practical. Integrate them promptly into `develop`; retain dependency
   order when tooling needs an engine API change. No permanent tools branch.
3. Merge `develop` into an active topic branch to acquire shared improvements.
   Do not rebase published or measured commits; preserve their identity and
   receipts. Worktrees may isolate simultaneous work, with distinct build dirs.
4. Verify relevant correctness and player isolation. A selectable implementation
   may be merged into `develop` while strength status remains provisional.
   Code inclusion does not automatically enable an idea in the working profile.
5. Test candidate and control with the same current framework, net, book,
   budget and runner; record all intended differences. An old tagged baseline
   profile may be materialized on newer source for a new matched comparison,
   but that binary is not the historical binary and its result is new evidence.
6. Record results and retain useful, inconclusive and parked alternatives. When
   adopting a combination, freeze a new profile/checkpoint and its artifacts.

For example, after committed work on `exp/history-update`, integrate reusable
commits on `develop`, merge `develop` back into the topic, then merge the
correctness-checked selectable feature into `develop`. Use normal merges for
shared history; targeted cherry-picks are appropriate for genuinely isolated
fixes, not copying whole search files. Never merge unrelated historical branch
stacks solely to recover a tool that can be ported in a focused commit.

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
