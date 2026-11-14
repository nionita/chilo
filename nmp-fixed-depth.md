# NMP fixed-depth node-efficiency experiment

Current status (2026-11-14): the calibration pilot, first 2k-root/depth-12 BO
and held-out comparison are complete. The bootstrap `[-100,21,4]` timed SPRT
is still active; a captured 30,280-game snapshot shows +3.20 +/- 2.93 ordinary
Elo, normalized LLR 1.64 against +/-2.94, not H1 acceptance. The operator
confirmed the run remains active. No default or working profile is promoted.
BO point 43 `[-51,5,4]` remains the other parameter candidate. See
`experiments/nmp-parameter-followup.md` for evidence, final-result handoff and
fresh timed preparation on the current framework. No new NMP shapes are planned.

## Shared search workflow — 2026-11-14

`develop` now retains these tools alongside other selectable search techniques;
see `search-experiments.md` and `AGENTS.md`. The new shared working profile uses
logarithmic LMR, spsa150b, legacy NMP, RFP off and g4t4. It does not replace the
c07/RFP-enabled control or the ongoing NMP SPRT contract described below.
The historical NMP branch, binaries, measurements and settings stay frozen;
new NMP ideas on the working profile require fresh matched comparisons.

## Status and lineage

Branch `nmp-fixed-depth-bo` starts from RFP closure commit `c32409a`, retaining
the recent futility BO and selfplay tools. It selectively ports NMP formulas
from `61dc6ac` on `gated-dynamic-nmp`, not that old branch's whole search file.
Historical motivation and gate-sweep evidence remain at
`5d83d22:null-move-pruning-experiment.md`; that branch is not rewritten.
RFP evidence and pending timed tests are summarized in `futility-tuning.md`.

## Frozen experimental control

- Source: `c32409a4f01e3dc9e0e1cb81989b6e5a63c91e6a` (before this NMP port).
- Executable: `~/Tune/Engines/chilo-0.7.6-nmpctl-c07-r100d6-avx2`.
- SHA-256: `e8fd64e33196a495cf0d2d77decf939a51f5827d284e5ccd097ec7493fec14be`.
- Network: `~/Tune/nmp/artifacts/chilo-g4t4-64x8.bin` (explicit runtime weights).
- Network SHA-256: `3ff2e4047e308f714e2f970fdd2146f71d26108a0491744c53b7f0417d7c1d0e`.
- Futility: c07 `[19,68,134,204,249]`.
- RFP: linear 100 cp/ply through depth 6; not nonlinear or 75/6.
- NMP: legacy eligibility and child depth `d-1-(d>10?4:3)`.
- Receipt with exact build command: `~/Tune/nmp/artifacts/control.json`.

This is an operator-chosen experimental basis, not a newly SPRT-accepted best.
The net comparison is still pending final strength evidence. Later timed SPRT
must compare NMP changes only, using the same framework, weights and other
pruning parameters. Never rebuild or overwrite the frozen control in place.
Artifact identity/hashes were checked without launching a search or match.

Local run root: `~/Tune/nmp/{artifacts,corpora,configs,runs,logs}`; versioned
executables live in `~/Tune/Engines`. Historical `~/Tuning/nmp/` evidence stays
separate. Add the new root and frozen engine artifacts to disaster-recovery
backup coverage before relying on them for long-term evidence.

## Opt-in NMP port

`CHILO_NMP_GATED_DYNAMIC=0` preserves legacy NMP (normal default).
With `=1`, existing structural guards remain and two gates are added:

```
beta >= CHILO_NMP_MIN_BETA                         # default -2000
staticEval >= beta - depthMultiplier*d + offset  # defaults 10, 400
R = base + d/depthDivisor + max((staticEval-beta)/evalDivisor,0)
childDepth = d-R                                 # defaults 3, 4, 512
```

The reduction includes the null ply: do not subtract it twice. Constants are
the old branch's named `CHILO_NMP_*` overrides, isolated per build. RFP's static
evaluation is reused when available. NMP gate evaluations are reused later by
classic futility. TT/undo/stop/leaf behavior is retained. No cut-node tracker,
new verification search, unrelated reduction change or default promotion is
included. Preliminary BO dimensionality/ranges remain a decision after a gate
sweep; preserve legacy control as a separate candidate, not as an implied point
inside the dynamic parameter space.

Both normal release regression suites (legacy and gated/dynamic builds) pass,
including fixed-node interruption, retained leaves, RFP context isolation and
exact NMP gate/reduction boundary checks. These are bounded correctness checks,
not corpus measurements, optimization steps or playing-strength evidence.

## Measurement contract

Optimize total nodes for all normal iterative-deepening iterations through a
fixed target depth. Reset TT/history per root position; use one worker on the
cloud. This is a hypothesis about search efficiency, not proof of correctness
or strength. Multiple target depths should expose whether any minimum emerges
and stabilizes. Keep per-position nodes, scores, mates, moves and NMP counters.
Every candidate must finish the same positions: timeouts/incomplete depths
invalidate the measurement, not reduce the objective or silently drop a FEN.
Frozen artifacts, corpus/order and depth enter a strict resume fingerprint.
The current `run_fixed_depth_node_matrix.py` is not yet suitable unchanged:
its worker restriction excludes one worker, and its resume identity is too weak
for this new contract. Reuse components, not historical observations.

Use a raw node sum (or its logarithm) as the BO target. Do not replace it with
the sum of per-position logarithms or discard expensive outliers: those would
change the question. Reuse generic tinibo modeling/orchestration patterns;
regret and game-outcome labels are incompatible with this new objective.

## Approved corpus and staged pilot

Operator-approved source: completed c07 vs spsa150b timed-SPRT PGN, 52k games,
`~/fastchess/sprt-runs/c07-spsa150b/games.pgn` (about 253 MB). Its fastchess
comments contain mover-side root scores, depth and nodes. The corpus must use
the position BEFORE each played move, with its corresponding search score.
Sample eligible move occurrences uniformly, excluding mate-scored roots once
from recorded scores. Do not balance phases, filter for NMP applicability or
deduplicate frequent positions out of the natural distribution. Terminal
positions and unsearched book moves are not searched-root samples. Keep score
filtering fixed across candidates. Missing/malformed scores must be counted and
reported, not silently treated as non-mates.

Split by whole game, preferably by opening pair when identifiable; then sample
within each partition. Retain late phases, pawn-only roots and easy positions.
Resign/draw adjudication truncates late games: the resulting population reflects
this game source, not an unadjudicated all-chess distribution. A second game
source may be useful later; it is not silently mixed into the initial corpus.

Approved pilot: 100 development and 100 held-out roots, depths 10/12/14,
a one-dimensional gate-offset sweep before a BO pilot. Initially evaluate
development only, reserving held-out roots for checking promising settings.
`sample_nmp_roots.py` implements deterministic reservoirs and records sampling
provenance. `requirements-nmp.txt` declares the locally installed PGN parser;
the cloud pilot needs only Python's standard library, not python-chess/tinibo.

`run_nmp_depth_pilot.py` uses a single worker, fresh processes per root, explicit
weights, node/watchdog caps, complete-depth checks, a checksummed/fsynced journal,
exclusive writer lock and a config/artifact/runner fingerprint. `--resume` can
recover a torn final journal tail; earlier corruption is fatal. STOP is checked
between positions and respected on restart. After any incomplete position the
remaining positions in that candidate/depth cell are marked skipped, and its
node-sum objective is null/invalid, never a misleading partial total. This is
a pilot resource safeguard, not permission to compare different subsets.
Other candidate/depth cells continue so calibration still produces diagnostics.

The initial package compares the legacy control with dynamic gate offsets
0/100/200/400, holding all other NMP constants at the historical defaults.
Caps are 100M nodes and 600 seconds per position, for calibration only. If a
cell fails, inspect its record and adjust depth/budget in a fresh fingerprinted
run before making optimization claims. `--dry-run` verifies the full contract
without launching engines. No expensive corpus search or cloud launch has
occurred on the local host.

## Prepared corpus and cloud package — 2026-10-29

The complete 52,000-game PGN contained 5,294,094 scored root occurrences:
5,279,428 were eligible and 14,666 mate-scored roots were excluded. No
unscored/malformed roots were encountered. Source PGN SHA-256:
`8fa5e1ee9d7299e38caf5e849e94ac17d23e4ec68dc4829710d1d81fbab9062b`.
Seed 20261029 produced 100 roots per opening-group partition, with no shared
games. Development spans 3–30 pieces and source plies 2–239 (20 roots have
at most eight pieces); held-out spans 4–32 pieces and plies 1–375 (17 roots
have at most eight pieces). These are measured sample properties, not strata.
The root is reconstructed BEFORE the played move, using its recorded search
comment; FEN preserves counters/EP state but not the game's repetition history.
Per-root provenance allows later reconstruction if that distinction matters.

Corpus/provenance: `~/Tune/nmp/corpora/c07-pilot1/`. The 100 held-out roots
remain local and are not evaluated or shipped in the first package.
Cloud package: `~/Tune/nmp/packages/nmp-gate-pilot1-linux.tgz`, source
`6ee9404`, SHA-256
`a430bdb21700fdd49456e787fee759e18b7edf5e1d2686c4fb81a3aa91aa6efd`.
It contains five AVX2 binaries, g4t4, 100 development FENs, corpus metadata,
the standard-library pilot runner, config and hash-verifying launchers. No
PGN, virtual environment, BO numerical runtime or historical journals are
transferred. Staged dry validation passed without launching engines.

Legacy and dynamic release regressions, dynamic state-validation regressions
and all six Python pilot/sampling tests passed. Tests cover actual mock UCI
I/O/watchdog handling, checksum/torn-tail recovery, STOP/resume, artifact
mismatch rejection, objective invalidation and correct pre-move sampling.
Start commands and minimal result collection are in the package README.
Runtime/depth calibration remains pending the operator-started cloud pilot;
BO proposal integration follows only after inspecting that evidence.

## Pilot 1 results — received 2026-10-29

All 1,500 root searches completed their target depth (15 candidate/depth cells,
100 development roots each), with zero invalid cells. Total measured process
time was 4,224 seconds (70.4 minutes). The largest individual search used
67.22M nodes and 99.0 seconds, below the 100M-node/600-second safeguards.
Held-out roots remain unevaluated. Node totals include iterative deepening.

| NMP variant | Depth 10 nodes | Depth 12 nodes | Depth 14 nodes |
|---|---:|---:|---:|
| Legacy control | 21,808,945 | 84,423,721 | 312,811,560 |
| Dynamic gate 0 | 20,127,556 (-7.71%) | 78,811,287 (-6.65%) | 301,202,808 (-3.71%) |
| Dynamic gate 100 | 26,358,566 (+20.86%) | 109,610,430 (+29.83%) | 416,013,304 (+32.99%) |
| Dynamic gate 200 | 32,267,284 (+47.95%) | 127,783,660 (+51.36%) | 582,853,462 (+86.33%) |
| Dynamic gate 400 | 33,699,131 (+54.52%) | 138,283,016 (+63.80%) | 712,022,362 (+127.62%) |

Gate 0 is the measured node-efficiency leader at every tested depth, but lies
at the boundary. This sweep has NOT established an interior minimum or an
optimal NMP setting. Within the dynamic family, node totals rose monotonically
as the gate offset increased from 0 to 400. The legacy comparison also changes
the reduction formula; it does not isolate the gate alone.

The gate-0 saving shrinks with depth. It saves nodes on 70/100 roots at depth
10, 64 at depth 12, and 51 at depth 14 (46 depth-14 regressions, three ties).
At depth 14, position index 49 uses 25.68M nodes versus 18.75M in the control;
index 38 uses 13.70M versus 6.94M. The five most expensive gate-0 roots account
for 30.17% of its depth-14 work. This is consistent with substantial hard-root
effects, but the current diagnostics do not identify re-searches as their
cause. Gate 0 agrees with the control's move on 92/100 depth-14 roots; no
measured root was reported as mate. Neither agreement nor node savings proves
move quality or timed strength.

A sensible next screen is negative/near-zero gate offsets on the SAME
development roots at depth 14, holding reduction parameters fixed, before
choosing BO bounds. Keep the held-out roots reserved until selecting settings.
Deeper targets may subsequently test stability, but require a new resource
calibration; do not silently reuse incomplete or subset objectives.

Evidence: `~/Tune/nmp/runs/gate-pilot1/` includes derived `analysis.json`, the
returned per-position journal and summaries. Archive:
`~/Tune/nmp/results/nmp-gate-pilot1-results.tgz`, SHA-256
`57f2bd413a5bf9cecb056289a4195ce235c1bd3d9cc4c3f8a2ef8c182cdcfa2b`.
Verification covered the supplied transfer hash, original package/contract,
engine/net/input/runner fingerprints, all 1,500 record checksums, completed
depths and recomputed cell totals. No engine searches were rerun locally.

## First BO run — agreed settings and restart contract

The next experiment uses **2,000 development roots at depth 12**, newly sampled
from the same completed c07 PGN, with the same seed/opening-group partition and
recorded mate exclusion. Its labels are NOT interchangeable with the 100-root
pilot. `~/Tune/nmp/corpora/c07-bo1/` preserves the 2k development roots and a
separate, untouched 2k held-out sample. Both span 3–32 pieces; 411 development
and 378 held-out roots have at most eight pieces. No games cross the partition.

The three integer coordinates are **[gate offset, gate depth multiplier,
reduction base]**, bounded by **[-400,400], [5,30], {2,3,4}**. Min beta -2000,
depth divisor 4, eval divisor 512, c07 margins, linear RFP 100/6 and g4t4 remain
fixed. Reduction includes the null ply. There are **24 explicit bootstrap
points**, eight per base (gate-box corners plus Latin-stratified interior
points), then **24 BO-guided attempts**. The full feasible 62,478-tuple integer
pool is scored rather than a local/global 20/80 mixture. Exact repeats are
excluded: deterministic remeasurement of this fixed corpus adds no information.

`run_nmp_bo.py` minimizes log(total nodes), preserving the raw-sum minimum;
it never sums per-root logarithms. The surrogate is scaled-input ARD Matern-5/2,
LCB kappa 0.5, learned residual noise with explicitly zero measurement variance,
and normalized length-scale bounds [0.05,10]. Failed/incomplete evaluations have
no objective and are never fed to the GP as cheap measurements or penalties.
Invalid bootstrap points block entry into BO until coverage/resource issues
are understood. An invalid later BO attempt consumes budget and is reported.

The cloud compiles each tuple once from committed, hashed source and retains
the hashed binary; no search-API changes or new control defaults are introduced.
The existing cloud g4t4 and NumPy environment are reused. `g++` is a declared
dependency, checked without apt/sudo installation. tinibo source is bundled
at its committed revision, with synthetic ARD/checkpoint qualification before
starting. No historical journals, PGN, virtualenv or wheel bundle is transferred.

Restart is **per position**: proposed tuple/RNG/optimizer are reserved before
build/search, every completed root is checksummed and fsynced, and completed
measurement plus tell/checkpoint are committed atomically. A torn final root
record is discarded; earlier corruption is rejected. Crashing after evaluation
but before tell reuses the full journal rather than rerunning the point. Linux
parent-death handling prevents orphan searches from overlapping a restart.
All code, numerical runtime, compiler, source/net/corpus and depth/caps are
fingerprinted. A lock excludes concurrent supervisors. STOP is checked between
roots and persists across restarts; signal interruptions also checkpoint at
boundaries. The same launcher can be retried under cron without clearing STOP.

After stopping, `--extend-bo-points N` can raise the total BO-guided budget,
recording the change without discarding labels or altering a reserved tuple.
Other future-proposal changes require an explicit refit/import workflow, not
editing a frozen checkpoint; they do not logically invalidate compatible
measurements. Exact unchanged-run recovery remains strict.

Safety caps are 1B nodes and 3,600 seconds per root (not target budgets).
All 2,000 roots must reach depth 12 for a valid measurement. Journals and builds
stay on the cloud for recovery; initial result collection exports only compact
state, summaries, identities and the lightweight runner log. It is not a full
evidence backup or machine-migration package. Held-out/deeper checks and timed
SPRT remain separate decisions after the node-objective search.

## BO 1 results — received 2026-10-31

All **48 unique tuples** completed valid 2,000-root depth-12 measurements:
24 fixed bootstrap points and 24 guided points, reporting 96,000 completed
root searches. No invalid evaluations or missing/pending proposals were
reported. Summed evaluation time was **39.81 hours**: 24.55 bootstrap and
15.26 BO; runner timestamps span about 40 hours including compilation/fitting.

Coordinates below are `[gate offset, gate depth multiplier, reduction base]`.

| Measured candidate | Tuple | Total nodes | Origin |
|---|---|---:|---|
| BO point 43 (index 42) | `[-51,5,4]` | **1,675,328,820** | Best overall |
| Bootstrap point 21 (index 20) | `[-100,21,4]` | 1,706,653,577 | Best bootstrap |
| Best measured base 3 | `[-100,8,3]` | 1,889,669,647 | Bootstrap |
| Best measured base 2 | `[-400,5,2]` | 2,427,342,167 | Bootstrap |

The guided phase improved the best bootstrap node sum by **1.835%**. The
winner's gate is `E >= beta - 5*d - 51` (also beta >= -2000); total reduction
is `4 + d/4 + max((E-beta)/512,0)`, searching at `d-R`. Other engine/net/RFP
settings remain frozen as agreed. Its measured executable SHA-256 is
`8d70774315fe461e39eba1faab33776b8c0e3e5e41ea345128f4fdbfe38bdfc6`.

Bootstrap covered all three bases and the gate-box corners/interiors. Every
guided proposal chose base 4; the early guided proposals sampled broadly in
offset at multiplier 30 or 5, then mostly exploited offsets near -60 at 5.
The best was found at point 43; the last five did not improve it. No duplicate
measurement bug occurred. Both base 4 and multiplier 5 are parameter bounds,
so the result does NOT establish a global or interior optimum.

All guided fits put the multiplier length scale at its upper bound 10,
whereas offset scales were roughly 0.31–0.41 (normalized coordinates).
This indicates that the fitted model treats the multiplier as weakly varying
over this domain; it does not prove the parameter is irrelevant. No small-
length-scale isolated-point collapse like the earlier game-outcome BO run
was observed. The concentration of proposals still needs held-out assessment,
not an assumption that fitting this corpus establishes general performance.

There is NO measured legacy-control node sum on these same 2,000 roots.
Do not compare these totals to the 100-root pilot or claim a control-relative
gain. A sensible next check is the winner and the different best-bootstrap
tuple against the frozen control on the untouched held-out set at depth 12,
then deeper checks as resources permit, before selecting timed SPRT tests.
No strength claim or automatic promotion follows from the node-sum result.

Compact evidence and derived analysis:
`~/Tune/nmp/runs/bo1/`. Archive:
`~/Tune/nmp/results/nmp-bo1-2k-d12-linux-results.tgz`, SHA-256
`cdef261b5d931ec4e3b90045f98cc5e0df1100bf62bd4d0f55b4183c9fb48443`.
Verification matched the supplied hash, original package, source/net/corpus/
runner/tinibo identities, manifest fingerprint, ordered unique tuples,
bootstrap plan, log-node targets and checkpoint/summary consistency. This
compact export does NOT contain root journals or built binaries: their
reported hashes were retained, but no raw per-position audit or cross-runtime
checkpoint restoration was attempted. Preserve cloud `run/measurements` and
`run/builds` for recovery and future requested diagnostics. No engine searches
were rerun locally.

## BO 1 held-out check package — 2026-10-31

`package_nmp_heldout.py` prepares a serial depth-12 comparison on all 2,000
untouched held-out roots, selecting the measured BO winner `[-51,5,4]` and
best bootstrap `[-100,21,4]` plus the frozen legacy control. It derives the
two exact cloud artifact paths from the BO build-key contract and pins their
reported executable hashes. No candidate is rebuilt, no development label is
reused as a held-out label, and no node improvement is assumed in advance.

The small package contains only the missing held-out FENs, corpus receipt,
config, committed evaluation runner and launch/verification/collection scripts.
Existing cloud BO artifacts, pilot control and g4t4 are verified externally.
System Python's standard library suffices: no BO fit, NumPy environment or
compiler is needed for this evaluation. Runtime estimate is 2–3 hours for
6,000 root searches; actual difficult-root effects remain unknown.

The runner now enables parent-death handling for its child and traps shutdown
signals to stop at root boundaries. A shutdown-failed unfinished root is not
committed and will be retried. Existing completed-root records remain reusable
within the new package's frozen contract; historical run scripts are not
modified remotely. STOP/resume, hash checks and incomplete-cell invalidation
remain in force. All 12 NMP preparation/BO/evaluation tests pass.

Keep cloud `nmp-bo1-2k-d12-linux/run/builds` and the earlier pilot artifact
folder until verified independent replacements exist. No evaluation is launched
by package preparation or verification. Returned per-root rows are requested
for paired comparisons and outlier analysis; no full BO history is required.

## BO 1 held-out results — 2026-10-31

All 6,000 searches completed depth 12 on the untouched 2,000-root held-out
set, with no invalid cells. Frozen c07 futility, linear RFP 100/6 and g4t4
were unchanged. Coordinates are `[offset, depth multiplier, reduction base]`.

| Candidate | Parameters | Total nodes | Change vs legacy | Search time |
|---|---|---:|---:|---:|
| Best bootstrap | `[-100,21,4]` | 1,759,991,914 | **−13.38%** | 38.09 min |
| BO winner | `[-51,5,4]` | 1,766,970,094 | **−13.04%** | 38.52 min |
| Legacy control | Legacy NMP | 2,031,961,722 | — | 43.68 min |

Total measured search time was 2.00 hours. The bootstrap tuple used 0.395%
fewer nodes than the BO winner here, reversing their development ordering.
Both generalize their node-efficiency advantage to held-out positions, but
the small development improvement from BO does not survive this comparison.
The bootstrap tuple saved nodes on 1,428 roots, cost more on 560 and tied on
12; the BO winner saved on 1,404, cost more on 584 and tied on 12. Their
best-move agreement with control was 81.0% and 80.1%, respectively, so equal
nominal depth does not imply identical search results or tactical reliability.
These are efficiency results, not playing-strength evidence. A deeper check
and ultimately timed SPRT remain the tests before promotion; no new match or
optimization was launched while analysing this result.

Verified the source archive hash, original package/config receipts, frozen
artifact identities, input/runner fingerprints, all journal checksums,
contiguous per-candidate position coverage, completed depths and recomputed
node/time totals. Evidence and derived paired analysis are retained at
`~/Tune/nmp/runs/bo1-heldout/`; archive at
`~/Tune/nmp/results/nmp-bo1-heldout-d12-linux-results.tgz`, SHA-256
`0abd670d31813a39bd1fdc58040b0cc07604a03118c49f644bf9180fd1299226`.

## First timed NMP SPRT prepared — 2026-11-11

The operator adopted g4t4 after its spsa150b network comparison reached
52,000 games: +2.75 +/- 2.37 Elo, LOS 98.86%, draws 34.75%, LLR 2.13
against bounds +/-2.94 (normalized SPRT [0,2]). This was game-cap
inconclusive, rather than formal H1 acceptance. Both sides of the NMP test
use the same frozen g4t4 artifact regardless of that network decision.

First challenger: bootstrap `[-100,21,4]`, locally named
`~/Tune/Engines/chilo-0.7.6-nmpboot-avx2`. It was rebuilt from the exact
source snapshot shipped for BO, with every source/header hash checked against
the BO measurement manifest. It is a local rebuild, not the byte-identical
cloud executable. Its adjacent JSON receipt records compiler, command,
source hashes and executable/net/control hashes. The frozen legacy control
was verified and retained unchanged. UCI/ready handshakes passed for both.

Dedicated config: `~/Tune/nmp/configs/sprt-nmpboot.json`; launcher:
`~/Tune/nmp/configs/start-sprt-nmpboot.sh`. The fast config's opening book,
adjudication and reporting are retained: 6+0.1, concurrency 2, normalized
SPRT [0,2], alpha/beta .05, maximum 52,000 games. Both engines have c07
futility and linear RFP 100/6; only NMP differs. Output run directory:
`~/fastchess/sprt-runs/nmpboot-vs-nmpctl-g4t4`, console log:
`~/fastchess/logs/nmpboot-g4t4.log`. Wrapper dry-run passed; match not launched
during preparation.
