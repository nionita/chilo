# Ordinary transposition keys for root-only WDL filtering

`root_nnue` now uses ordinary NNUE TT keys. If fifty-move evaluation damping
is enabled, it uses the existing clock-aware damping key. The legacy WDL
and tree filtering keys are unchanged. The engine still clears caches on
policy and table changes. Root searches with a reduced legal set do not
write an unrestricted exact score. This also applies to caller-restricted
`root_nnue` searches when ranking is unavailable.

## Fixed-depth comparison

The 200 natural starts are the same ordered sample previously measured
against commit `4bde76e`. The sample has 50 starts each with three, four,
five and six pieces, from the preserved endgame book. Both engines use
PV-before, spsa150b, legacy NMP, RFP off and the frozen g4t4 net. Each
position and policy uses a fresh process and TT. The ledger counts all
nodes through the completed depth. It excludes probe work that does not
count as a search node.

| Group | Depth | WDL off | Old root NNUE | Fixed root NNUE |
|---|---:|---:|---:|---:|
| All 200 starts | 10 | 7,775,236 | 17,074,605 | 7,603,280 |
| All 200 starts | 12 | 22,199,932 | 79,739,640 | 22,111,538 |
| 100 uncovered starts | 12 | 14,807,517 | 32,610,900 | 14,807,517 |
| 151 starts retaining every move | 12 | 17,415,317 | 52,839,763 | 17,415,317 |
| 49 starts excluding moves | 12 | 4,784,615 | 26,899,877 | 4,696,221 |

The fixed implementation matched WDL off on **all 151 roots with an
unchanged move set** at both depths, including scores, PVs and node counts.
Root ranking status and admitted counts remained identical to the old
implementation on all 200 starts. Among the 49 filtered starts, the
depth-12 total was 1.85% lower than WDL off, and 12 best moves differed.
The 200-start total was 0.40% lower at depth 12. Those node counts establish
TT parity when the move set is unchanged. Lookup time and strength remain
unmeasured.

At 480k nodes the admitted moves in rounds 752 and 1257 were unchanged by
the TT fix. Round 752 still rejects `Kd4` and now chooses `Rh6`. Round 1257
continues to admit both queen checks and chooses `...Qd2+`.

The real-table search-entry suites passed in release and state-validating
builds. The new checks cover ordinary warm TT reuse, damping keys,
suppression of exact entries for filtered and restricted roots, and an
ordinary exact entry for an unrestricted root. Existing tests still cover
tree filtering across different reversible histories.

## Reproduce

Build AVX2 with the profile above and run with Python and python-chess:

```sh
run="$HOME/Tune/futility/syzygy-wdl4-endgames-timed-20261118"
python experiments/evidence/syzygy-root-nnue-tt/check.py \
  --engine build/wdl-root-tt-fix/release-avx2/chilo --weights "$run/weights.bin" \
  --tables "$HOME/Tune/syzygy/3-5-piece"
CHILO_SYZYGY_PATH="$HOME/Tune/syzygy/3-5-piece" make search-entry-tests
```

`before.jsonl` pins the ordered FENs and the original measurement.
`after.jsonl` includes the executable, net and table manifest hashes,
both special replays, and the full paired measurement.
