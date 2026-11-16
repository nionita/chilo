# Chilo 0.8.0: performance acceptance and experiment integration

Decision recorded 2026-11-15. Branch: `exp/movegen-state-redesign`.
Implementation: `8df4086`; version bump: `8444bbe`.
Pre-redesign reference: `89d62c589687dba7b41e71e080da1b0c53010dc2`.

**Execution update, 2026-11-16:** the operator freed the host and authorized the performance run. It completed; see [results and evidence](movegen-redesign-performance-results.md). The historical deferral below is no longer pending. Integration has not been performed.

## Decision: no separate SPRT for this refactor

The change is intended to preserve search behavior while improving move
representation, legal generation and do/undo. Its acceptance gates are
correctness, search equivalence and raw performance. Do not schedule a separate
SPRT merely to accept this refactor when those conditions hold.

The existing bounded comparisons matched move ordering, hashes, scores, nodes
and PVs. This is evidence, not proof of identical trees for all positions and
profiles. Expand these checks alongside the performance corpus. If a mismatch
appears, investigate and resolve it before interpreting speed results; do not
silently treat a changed search tree as an implementation speedup. An intended
search-behavior change would require a separate decision and experiment.

A local SPRT is currently running. Defer performance measurements until it has
finished and the host is otherwise idle. The operator authorized recompilation
for the version bump; that does not authorize benchmarks or another match.

## Deferred performance protocol

1. Freeze a representative corpus of hundreds to thousands of positions before
   measuring either engine. Prefer 1,000 roots spanning openings, middlegames,
   endgames, checks and tactical positions. Record origin, selection seed,
   ordered FENs and corpus hash. Keep targeted special-move cases as separately
   reported diagnostics rather than silently overweighting the natural corpus.
2. Build reference and candidate in isolated directories. Record source commits,
   compiler/version, flags, architecture, executable and NNUE hashes. Match
   profile/options, hash size and all search settings. Use the existing
   fixed-depth runner and its explicit per-engine options where supported;
   inspect its reset, timing and output semantics before use.
3. Fix completed depths rather than wall-clock budgets. Choose depths in a small
   unscored calibration pass so individual searches are long enough for useful
   timing, then freeze the depth schedule for both engines. Do not choose depths
   separately by engine or drop difficult positions after seeing results.
4. Run one engine at a time with one worker, on the same pinned CPU, with no
   competing SPRT or compilation. Keep CPU power/frequency policy and thermal
   conditions consistent. Start each measured root with equivalent clean TT,
   history and repetition state. Exclude process startup, network loading and
   table initialization from search timing; apply the same warm-up procedure.
5. Use at least four measured passes with balanced A/B then B/A order. Preserve
   per-root, per-pass measurements and failures. If variance is too large to
   distinguish the effect, report the result as inconclusive and investigate
   host conditions before adding more runs.
6. For each profile/root/depth, compare completed depth, score, best move, PV,
   total and completed nodes, plus available deterministic search counters.
   Check ordered legal/noisy move lists separately. These are practical
   equivalence checks, not a formal tree-identity proof. Investigate any
   discrepancy before accepting its timing comparison.
7. Report total search time and its ratio, aggregate NPS (total nodes divided
   by total time), and per-position candidate/reference time ratios: median,
   geometric mean, P10/P90, worst regressions and their FENs. Include pass-to-pass
   variability and results by phase/profile. Do not average individual NPS
   values as a substitute for aggregate throughput.
8. Accept only after correctness and equivalence checks pass and a repeatable
   aggregate improvement exceeds observed run-to-run variation. Investigate
   localized regressions; if they remain, present them explicitly for the
   integration decision. No numeric speedup is claimed in advance.

Keep scalar and AVX2 comparisons separate. The normal source defaults and the
selected `search-01-logquiet` working profile are distinct configurations;
exercise the profiles intended for integration explicitly. No benchmark, match,
cron job or cloud launch follows automatically from this document.

## Five integration steps after favorable performance results

1. **Merge into `develop`.** Merge the validated redesign into current develop
   after correctness, equivalence and performance results support it. Resolve
   conflicts against current code and rerun affected checks on the merged tree.
2. **Update experiment branches when work resumes.** Before developing a new
   variant, bring its branch up to current `develop` by fast-forward or merge,
   adapting Move/Position consumers where needed. Do not update inactive
   branches solely to propagate the rewrite. Preserve historical branches,
   measured commits and frozen artifacts; do not rewrite experimental history.
3. **Verify each affected experimental configuration against its old version.**
   Hold its net and settings fixed, run correctness checks and compare ordered
   moves, scores, PVs and nodes. Preserving the default profile alone does not
   establish that every selectable experiment remains equivalent.
4. **Use the common framework for future comparisons.** Rebuild both opponents
   on the updated framework with new receipts and hashes. Existing results keep
   their original provenance, and ongoing tests finish/resume with their frozen
   binaries and runners. Do not mix old/new timing labels or modify existing
   fingerprints to reuse a checkpoint. Infrastructure integration does not
   select a new search profile or establish playing-strength gains.
5. **Advance `main` separately.** Select a release checkpoint explicitly after
   integration. Preserve immutable baseline tags and profile identities; create
   new identities when selecting a new baseline rather than moving old tags.

## Evidence to retain when executing this handoff

Store the frozen corpus/depth schedule, build receipts, profile and input hashes,
raw pass measurements, equivalence failures (if any), summary tables and the
integration decision together. Existing local pre-integration comparison
artifacts are under `build/movegen-redesign-validation/`; durable correctness
coverage is in `movegen_redesign_tests.h` and the engine regression suite.
