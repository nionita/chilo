# Search handoff, 2026-11-20

This handoff records the November 20 checkpoint. Later decisions and match
identities are in the [DTZ+WDL adoption](syzygy-01-dtz-wdl-shared-tt4.md) and
[UCI cleanup and Barbarossa record](uci-cleanup-and-barbarossa-20261122.md).

## Adopted baseline

`search-02-pv-before` was adopted after H1 at 10+0.1 against
`search-01-logquiet` (+17.50 ± 5.80 Elo in 8,248 games). Fixed-node
comparisons at 120k and 480k nodes per move had also accepted H1.

Commit `82fc3e1` made the same profile the ordinary build default on
`develop`. It embeds the exact `g4t4-64x8` weights and uses `log_quiet`,
`subtract_one_before_clip`, all passed pawns protected, spsa150b futility
`[0,40,158,488,754]` at depths 1–5, legacy NMP, RFP off, and all QS
promotions. The frozen runtime weights have SHA-256
`3ff2e4047e308f714e2f970fdd2146f71d26108a0491744c53b7f0417d7c1d0e`.
The new plain build matched the explicitly configured reference on 100
middlegames and 20 endgames at 30k or 120k nodes, including scores, moves,
completed depths and node counts. Engine, restoration, perft, UCI, and
fixed-node match configuration tests passed.

The immutable evidence tag `baseline/search-02-pv-before` still points to
`633116d`. Build defaults and a run's effective settings can differ when
the user selects overrides. In UCI, explicit `--weights` and same-name
sidecars can select a different net. Fresh fixed-node JSON inherits omitted
LMR policies from the engine but still requires explicit weights and
futility margins. Historical runs use their original artifacts.

## Syzygy comparisons

These finished at 10+0.1 on the same adopted search settings and exact
external g4t4 weights for both sides. The frozen binaries came from the
Syzygy experiment line. Its first DTZ commit, `9c4c0a1`, was based on
`6343a4f` on the WDL tree-filter branch. That lineage forked from
`develop` at `f4374cc`. Plain builds from those old commits use g3hl2q2
and legacy LMR unless the build or launcher applies the tested settings.

| Comparison | Source | Games | Outcome |
|---|---|---:|---|
| Root DTZ vs TB off, endgame book | `9c4c0a1` | 3,358 | +1.97 ± 1.20 Elo |
| Original DTZ+WDL vs root DTZ, endgame book | `8f13af3` | 3,358 | +0.31 ± 0.97 Elo |
| Original DTZ+WDL vs root DTZ, general openings | `8f13af3` | 2,000 | −33.81 ± 11.44 Elo, normalized SPRT [0,2] capped at LLR −1.52 inside ±2.94 |

The audit verified the frozen file hashes, compiled profiles, saved
options for both players, and completed PGN counts. Each match used the
same executable on both sides, a four-piece limit on enabled sides, two
concurrent games, paired colors, and no fastchess adjudication. Frozen
receipts and final states are stored with the [session evidence](evidence/syzygy-dtz-session-20261120/).
The full PGNs, logs and executable copies remain in their corresponding
`build/dtz1-endgames-timed-20261119/`,
`build/dtz2-endgames-timed-20261119/`, and
`build/dtz2-normal-sprt-overnight/` run directories.
An archive of those three runs and the two WDL comparison runs is stored
at `~/Tune/syzygy/chilo-syzygy-timed-evidence-20261120.tar.gz`, SHA-256
`c14afc32739fe2c4dfd8ab96be4a3994a754537adb7e60353b3d515de6b9b8fe`.

Other timed results on the endgame book provide context.
Original WDL bounds lost −4.45 ± 1.60 Elo against TB off. Root-only WDL
ranking with NNUE measured +1.55 ± 1.16 Elo and capped at LLR +0.82.
The bounded 100 cp NNUE correction measured −1.35 ± 1.33 Elo. Interior WDL
tree filtering cost 4.18× root-only time in the 31-position replay. The
sibling tie-break changed internal selections without changing any of
the 30 replayed root results. The detailed notes remain on the experiment
branches. The early notes saying DTZ had no match result describe the
state before the matches above.

## Shared-TT DTZ+WDL

Commit `0cc6a77` on `exp/syzygy-dtz-wdl-dirty` replaces the special TT
keying of `root_dtz_wdl` in that branch. It keeps the same UCI policy name
and the same root ranking, transition eligibility, and interior WDL
bounds. Ordinary keys and warm TT entries now carry across DTZ-ranked and
WDL-fallback roots. A cached bound can therefore influence a search where
a fresh WDL probe would be ineligible. The original version remains on
`exp/syzygy-dtz-transition-wdl`.

The 100-position depth-12 middlegame replay recorded zero WDL probes.
The revised policy matched root DTZ on every position, including
120,545,755 total nodes and 6,408,582 usable TT score returns. The
original combined policy used 132,987,147 nodes (+10.32%) and produced
5,714,330 usable returns (−10.83%). Real-table fixtures continued to show
WDL cutoffs and unchanged covered-root filtering. No timed match for
`0cc6a77` was located. The [per-position data and receipts](evidence/syzygy-dtz-session-20261120/)
preserve these diagnostics independently of temporary worktrees.

The staged Linux AVX2 executable is
`~/Tune/Engines/chilo-syzygy-dtz-wdl-dirty-avx2`, SHA-256
`19e487d914def23d384dbbad606bbc258d4cb005ec39e1ddc954702fcecebd80`.
It was built from the historical Syzygy branch before the defaults
promotion. Use external g4t4, `LMR=log_quiet`,
`LMRPVPolicy=subtract_one_before_clip`,
`SyzygyPath=/home/nicu/Tune/syzygy/3-5-piece` and `SyzygyProbeLimit=4`.
Select `root_dtz_wdl` for the candidate and `root_dtz` for the matched
control. The original and root-only binaries have separate names.

## Open decisions

The tablebase decision below describes the state at this handoff.
See the [subsequent adoption record](syzygy-01-dtz-wdl-shared-tt4.md).

- The [branch inventory](branch-inventory-20261120.md) records test,
  adoption, and merge status as of `82fc3e1`. Git ancestry alone does not
  imply adoption. This is a historical snapshot.
- PV-after versus PV-before is the next ready one-option LMR comparison.
  Earlier passed-pawn reductions still need a test-or-retire decision.
  Quiet-history saturation is a separate follow-up.
- The [queen-only QS cloud screen](qs-queen-only.md) ended cap-inconclusive
  at 15,000 pairs. Its frozen package used PV-exclude on both sides.
  The experiment is closed without adoption. All promotions remain the default.
- Root DTZ versus TB off on general openings is the next tablebase
  strength comparison. Then test shared-TT DTZ+WDL against root DTZ if
  transition strength remains a priority. No Syzygy mode was adopted
  or integrated into `develop` at this checkpoint.
- If integrating Syzygy, review the rule-draw/search-entry correction
  separately. Port table support and root DTZ in focused changes and
  retain the archived policy variants on their original branches.

## Documentation and memory

The checked-in experiment skill and current workflow now say to promote
engine defaults when adopting a new baseline. Older memory entries about
the overnight match starting, the 480k result still being pending, and
legacy source defaults are historical. The completed results and current
defaults above are the source of truth. The original untracked WDL design
note in the main checkout was left in place. Its substantive proposal is
preserved on `exp/syzygy-wdl-root-filter` and its descendants.
