# Native selfplay integration smoke tests, 2026-11-17

**All six runs passed: 60 games completed and independently verified.**
This establishes the exercised native-selfplay integration paths, not universal
correctness, playing strength or reliable KBNK conversion. Short fastchess TC
smoke tests remain; none were launched here.

## Frozen contract

Engine implementation: `f1d24a390b12da537f23e72736519225a8012681`, branch
`exp/search-entry-order`. A fresh isolated Linux AVX2 collector was built from
that committed source. No engine implementation or defaults were changed.
All runs use explicit `search-01-logquiet` parameters: original log-quiet LMR
policies, spsa150b margins `[0,40,158,488,754]`, legacy NMP, RFP off, all QS
promotions and frozen g4t4 SHA-256
`3ff2e4047e308f714e2f970fdd2146f71d26108a0491744c53b7f0417d7c1d0e`.

- 120,000 nodes per move, including interrupted-iteration work; one sequential
  worker. Actual process priority was checked as `nice=10` for every run.
- Five identical starts per run, each with players swapped: one frozen
  middlegame, the first supplied knight-sacrifice position, central KBBK,
  central KBNK and KRK starting at halfmove clock 90. Exact FENs in `cases.json`.
- TB is shared by both players. Enabled runs use installed WDL with limit 4;
  disabled runs use an empty path and limit 0. Damping is per player; enabled
  damping uses the fixed divisor 200.
- No resign, evaluation-draw or TB adjudication. Natural endings, with a
  200-move/400-ply safety cap. No game reached that cap.
- Five pairs / ten games per run, sequential opening order, seed 20261117.
  The native runner requires SPRT settings; normalized `[0,5]`, alpha/beta .05
  were retained without interpreting a strength result. Exhaustive enumeration
  of all 252 pair-score distributions through five pairs gives maximum absolute
  LLR 0.1028, below the 2.94444 boundary, guaranteeing the ten-game cap is reached.
  Audit source/output are preserved. Native results correctly say cap-inconclusive;
  the **PASS** below is an integration verdict, not SPRT acceptance.

`receipt.json` records source, compiler/build flags, binary/net/WDL hashes,
config paths and frozen inputs. The isolated binary and original native recovery
directories remain under `build/search-selfplay-smoke-20261117/`. `run.py`
checks hashes before each run, uses a supervisor lock, and can recover through
the native `--resume` contracts. Its supervisor lock/state/STOP location is the
repository's `build/` directory; each match also has its own native lock/STOP.
Historical tests and frozen damping artifacts were not changed.

## Results

| Run | TB | Damping A / B | Games | Mates | Draws | TB hits | Integration |
|---|---|---|---:|---:|---:|---:|---|
| 1 | off | off / off | 10 | 4 | 6 | 0 | PASS |
| 2 | on | off / off | 10 | 6 | 4 | 2,420,196 | PASS |
| 3 | off | on / on | 10 | 6 | 4 | 0 | PASS |
| 4 | on | on / on | 10 | 6 | 4 | 3,830,042 | PASS |
| 5 | off | off / on | 10 | 6 | 4 | 0 | PASS |
| 6 | on | off / on | 10 | 6 | 4 | 2,683,736 | PASS |

Across all runs: 4,081 played plies, 484,584,757 searched nodes and 408.572
seconds of summed game time. Shared-host timing is descriptive only.

All knight-sacrifice and KBBK games ended with White mating. All clock-90 KRK
games ended by the fifty-move rule, as intended for this boundary fixture.
KBNK remained unreliable: the mixed-damping, TB-off run produced one White
mate and one insufficient-material draw; the other KBNK games were draws.
These repeat one KBNK start under different policies, not independent strength
trials. Middlegame outcomes varied. No outcome is treated as a strength decision.

## Independent checks

`verify.py` passed all of the following on the completed evidence:

- All 60 checksummed journal records, pair ordering/player swapping, opening
  identities and compiled source/executable/network fingerprints.
- Every played move legal in python-chess; player assignment correct on each ply.
- Every recorded termination reason and game result agrees with independent
  board replay. This includes the observed threefold repetition, fifty-move
  draws, insufficient material, stalemates and checkmates.
- Every search stays within 120,000 total nodes, with completed nodes no larger
  than total nodes. Per-player node totals agree with the game journals, and
  run totals agree with native results.
- Both players' explicit damping settings agree with their manifest; native
  contexts are exercised by the mixed runs. TB counters are zero throughout
  every disabled run, and every enabled run has real hits, including the
  knight-sacrifice transition fixture.
- All six unchanged terminal resumes succeed without changing the journal.
  All twelve changed-contract resumes (damping and TB toggled independently
  for each run) are rejected with `resume contract mismatch`, without changing
  the journal. Exact outputs/hashes are saved in the recovery-check JSON files.

`verification.json` is the final machine-readable verdict; the partial file
retains an interim 40-game checkpoint. `games.pgn` annotates every move with
score, depth, nodes, TB hits, player and damping selection. Native manifests,
status/results, raw journals, validation output, priority checks and console
logs are preserved. Full correctness/state-restoration and UCI regression suites
were passed before these runs; they were not repeated without a source change.
