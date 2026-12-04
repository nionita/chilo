# Worktree and experiment closeout, 2026-12-04

The audit compared all 48 registered checkouts with `develop` at
`00b4c1d`. For each Markdown difference it separated changes made on
the topic from differences inherited from an older base. The surviving
checkouts had no uncommitted tracked Markdown edits.

## Decisions

- Keep Adjusted clock allocation, shared SEE values, LMR depth scaling
  and G5 training data open. Restore persistent checkouts for the two
  open branches whose original paths under `/tmp` had disappeared.
- The superseded delta experiments are reachable from the s35nd evidence
  tag. The calibrated +500 adoption and the current defaults stay on
  `develop`.
- c07 and PV-after reached inconclusive game caps. Their reports and
  frozen configurations remain in evidence tags. The current futility
  tuple and PV-before policy continue as the defaults.
- The Barbarossa worktrees contain historical investigation reports and
  older copies of the frontier-check, SEE and repetition notes. The
  adopted code and conclusions are already recorded on `develop`.
  Preserve the distinct tactical reports and executable identities as
  evidence.
- The divergence in the older Syzygy branches records alternative WDL
  mechanisms, bounded conversion tests and the native search-entry smoke
  matrix. Their evidence remains archived. The current DTZ+WDL policy and
  draw checks remain described by their adoption and regression notes.
- Rule-50 damping stays parked. The Windows build refs identify delivered
  binaries, and the old move-ordering refs describe historical probes.
  Preserve these roles with the exact source identities below.

## Working copies and artifacts

Twelve redundant existing worktrees and 33 stale registrations were
selected for removal. The audit identified 297 artifact paths. Of
those, 206 matched files in the prior Barbarossa evidence archive by
SHA-256. The closeout bundle adds 73 distinct files after deduplicating
by content. It contains replay data, validation and smoke outputs, the
Windows builds and receipts, and the PV-after result bundle. Its
inventory includes the Markdown file comparisons and maps each
preserved path to its verified copy.

- [Worktree evidence bundle](/home/nicu/fastchess/archives/chilo-worktree-closeout-20261204/worktree-evidence.zip)
- [Bundle checksum](/home/nicu/fastchess/archives/chilo-worktree-closeout-20261204/SHA256SUMS)
- [Prior Barbarossa evidence archive](/home/nicu/fastchess/matches/chilo-allfix-pruning-vs-barbarossa-60plus1-20pairs-20261124/analysis/barbarossa-replay-evidence-20261125.tgz)

## Local refs selected for retirement

A `develop` entry means the original tip is reachable from its history.
The other rows name a retained tag containing the original tip.
The four live experiment refs are outside this retirement list.

| Local branch | Tip | Preserved by |
| --- | --- | --- |
| `build/win-checks` | `4b69ab0` | `archive/build-win-checks-4b69ab0` |
| `build/win-simp` | `8f1eed1` | `archive/build-win-simp-8f1eed1` |
| `exp/adaptive-game-clock` | `57e49c7` | `evidence/qs-delta500-s35nd-20261204` |
| `exp/adopt-barbarossa-corrections` | `e14e9e8` | `develop` |
| `exp/adopt-pv-before-defaults` | `82fc3e1` | `develop` |
| `exp/adopt-qs-delta500` | `00b4c1d` | `develop` |
| `exp/barbarossa-depth2-allfix` | `247a333` | `evidence/barbarossa-search-investigation-20261125` |
| `exp/barbarossa-depth2-tree` | `856bcb3` | `evidence/barbarossa-depth2-tree-20261125` |
| `exp/barbarossa-tactical-replay` | `6f47ac3` | `evidence/barbarossa-tactical-replay-20261125` |
| `exp/barbarossa-timed-pruning` | `52a4bb1` | `evidence/barbarossa-search-investigation-20261125` |
| `exp/c07-futility-240k` | `5c2dc1f` | `evidence/c07-futility-240k-20261122` |
| `exp/document-search-handoff` | `a0913a8` | `develop` |
| `exp/frontier-checks` | `958e9ef` | `develop` |
| `exp/history-update` | `d780932` | `develop` |
| `exp/integrate-syzygy-shared-tt` | `c168393` | `develop` |
| `exp/legal-en-passant-hash` | `0ccb33b` | `develop` |
| `exp/lmr-check-policy` | `d780932` | `develop` |
| `exp/lmr-policies` | `2ae3457` | `develop` |
| `exp/lmr-pv-after-cloud` | `5a164c3` | `evidence/lmr-pv-after-480k-20261201` |
| `exp/movegen-state-redesign` | `f830a43` | `develop` |
| `exp/nmp-profile-workflow` | `d7e5975` | `develop` |
| `exp/nmp-variation` | `a86c342` | `develop` |
| `exp/partial-root-result` | `86edf12` | `develop` |
| `exp/qs-delta-margin-400` | `1f3ba92` | `evidence/qs-delta500-s35nd-20261204` |
| `exp/qs-delta-optimizer` | `bab3ead` | `evidence/qs-delta500-s35nd-20261204` |
| `exp/qs-queen-only` | `123614c` | `develop` |
| `exp/qs-stalemate` | `0789b41` | `develop` |
| `exp/repetition-scope` | `de8202c` | `develop` |
| `exp/retire-lmr-pv-policy` | `e1fd0ae` | `develop` |
| `exp/rule50-eval-damping` | `abbe5c7` | `evidence/rule50-eval-damping-20261117` |
| `exp/search-entry-order` | `2ca9942` | `evidence/search-entry-order-20261117` |
| `exp/search-estimates-skill` | `4bd115e` | `develop` |
| `exp/syzygy-dtz-root` | `382a052` | `develop` |
| `exp/syzygy-dtz-transition-wdl` | `8f13af3` | `archive/syzygy-dtz-wdl-dirty-0cc6a77` |
| `exp/syzygy-dtz-wdl-dirty` | `bda9293` | `develop` |
| `exp/syzygy-wdl` | `6742849` | `archive/syzygy-dtz-root-9c4c0a1` |
| `exp/syzygy-wdl-eval` | `fd2d738` | `evidence/syzygy-wdl-eval-20261119` |
| `exp/syzygy-wdl-root-filter` | `863b163` | `archive/syzygy-dtz-root-9c4c0a1` |
| `exp/syzygy-wdl-tree-filter` | `6343a4f` | `archive/syzygy-dtz-root-9c4c0a1` |
| `exp/tt-16-byte` | `da9536e` | `develop` |
| `exp/uci-option-cleanup` | `5bc25d0` | `develop` |
| `exp/uci-search-trace` | `f10c6e1` | `develop` |
| `exp/uncapped-check-extensions` | `635b297` | `develop` |
| `exp/uncapped-check-extensions-see` | `1d2693b` | `develop` |
| `fude1` | `1374cf8` | `develop` |
| `move-order-orda` | `5ed0628` | `archive/move-order-orda-5ed0628` |
| `move-order-ordb` | `9522504` | `develop` |
