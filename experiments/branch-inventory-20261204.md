# Search experiment inventory, 2026-12-04

The [closeout record](branch-closeout-20261204.md) lists the evidence anchors
and worktree cleanup that followed this inventory.

The pre-adoption `develop` tip was `8d9073f`. Of the 45 existing
`exp/*` refs, 26 were reachable from that tip and 19 held divergent
history. Reachability shows whether branch commits need integration.
Playing adoption follows the recorded experiments.

## Adopted from this session

[Calibrated +500 delta pruning](qs-delta500-adoption.md) is the default in
`search-06-qs-delta500`. The adoption branch ports the capture estimates
and exemptions onto current `develop`. The experiment checkpoint
`evidence/qs-delta500-s35nd-20261204` preserves the old clock and SEE
stacks, optimizer, and the basis used for the fixed-node and timed
results.

## Keep open

| Topic | Disposition |
| --- | --- |
| `exp/adaptive-clock-draft-admission` | Keep as the current Adjusted-clock line. The settings and traces are useful. A clock adoption needs a matched Adjusted-versus-Classic comparison on the current framework. Compare clocks without changing delta. |
| `exp/see350-no-delta` | Keep the SEE/ordering decision open. Both sides of the delta confirmation used the changed shared values. A direct old-versus-new piece-value comparison with +500 on both sides would isolate the effect. The historical branch is retained by the delta evidence checkpoint. |
| `exp/lmr-depth-scaling` | Its selectable code is already on `develop`. Keep the experiment open pending the 120k `0.40/5` cloud result. The package was prepared. The earlier `0.40/10` 60+1 result was −5.21 ±23.87 Elo. Keep scaling off as the default. |
| `exp/g5-training-data` | Keep the collector work open. Port and merge the paired root/leaf collection, game-based split and data tools in focused changes when ready. A pilot and production run are separate from code integration and the delta playing result. |

## Eligible for closeout or evidence-only integration

| Refs | Disposition |
| --- | --- |
| `exp/adaptive-game-clock` | Earlier version of Adjusted. The draft-admission tip and the delta evidence tag retain it. Retire this redundant ref after linking the clock history. |
| `exp/qs-delta-margin-400`, `exp/qs-delta-optimizer` | The default has been integrated by a targeted port. Preserve the tested versions and runner under the delta evidence tag and retire the historical refs when their worktrees are no longer needed. Reusing the optimizer on the adopted framework requires an explicit delta-off control, since its original build used the unset margin to select off. |
| `exp/c07-futility-240k` | Cap-inconclusive at −1.39 ±5.79 Elo. Preserve the committed result and cloud receipt and close. Keep spsa150b. |
| `exp/lmr-pv-after-cloud` | Cap-inconclusive at −0.69 ±4.61 Elo at 480k. Preserve the result and close. The sole PV-before policy is already on `develop`. |
| `exp/barbarossa-depth2-allfix`, `exp/barbarossa-depth2-tree`, `exp/barbarossa-tactical-replay`, `exp/barbarossa-timed-pruning` | Completed investigations with tip commits reachable from `evidence/barbarossa-search-investigation-20261125`, `evidence/barbarossa-depth2-tree-20261125` or `evidence/barbarossa-tactical-replay-20261125`. Record any missing evidence links and retire the diagnostic refs. |
| `exp/rule50-eval-damping` | Park the disabled option. The bounded conversion replay did not establish a reason to enable it. Preserve its tested source and result before retiring the ref. |
| `exp/search-entry-order` | The draw-first search behavior is present in the shared engine. Review the additional native selfplay smoke and recovery evidence for a targeted documentation merge or evidence tag, then retire the experimental stack. |
| `exp/syzygy-dtz-transition-wdl`, `exp/syzygy-wdl`, `exp/syzygy-wdl-eval`, `exp/syzygy-wdl-root-filter`, `exp/syzygy-wdl-tree-filter` | The [adopted DTZ plus WDL policy](syzygy-01-dtz-wdl-shared-tt4.md) is the playing baseline when tablebases are enabled. Preserve variant-specific results and tags, particularly any tip beyond the historical archive tags. The standalone policies can close as experiments. |

## Ref and worktree cleanup

Refs already reachable from `develop` include the adopted QS stalemate
and SEE fixes, repetition and en-passant fixes, frontier checks, SEE-gated
check extensions, partial-root results, search tracing, Syzygy integration,
16-byte TT, and the retired LMR PV selector. Their topic refs require no
further code merge. `exp/history-update` and `exp/lmr-check-policy` are
unused workflow placeholders. The queen-only QS and NMP closeouts already
retain their decisions on `develop`.

At the time of this audit there were 33 stale worktree registrations with
missing folders, mostly under `/tmp`. Their branches still exist. Review
and prune registrations independently of deciding which refs to retire.
The main workspace is the G5 worktree. The `develop` checkout now lives
under `.worktrees/develop`. Older non-`exp/*` refs include historical
futility, NMP, move ordering, NNUE, and Windows build variants. Keep those
as historical refs until their artifact provenance is reviewed.
