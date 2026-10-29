# NMP fixed-depth node-efficiency experiment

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
