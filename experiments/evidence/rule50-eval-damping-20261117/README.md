# Rule50 evaluation damping: bounded conversion replay

Implementation: `3287cdf843ffc30e8003103567e49baac360d082`, based on
`6742849`. Both policies use the same new Linux AVX2 executable, frozen g4t4
(SHA-256 `3ff2e4047e308f714e2f970fdd2146f71d26108a0491744c53b7f0417d7c1d0e`)
and explicit `search-01-logquiet` parameters: original log-quiet policies,
spsa150b futility, legacy NMP, RFP off, all QS promotions. Damping is the only
policy difference. Both players within each replay use the same setting.

The saved five KBBK and five KBNK starts retain clock zero. Each has two
player-swapped deterministic games. Off then on ran sequentially with one
worker at nice 10, 120,000 nodes/move, four-piece WDL enabled with limit 4,
no resign/draw/tablebase adjudication, and maxmoves 100. All games ended
naturally before the cap. This is ten distinct starts per policy, replayed
in pairs, not twenty independent trials. The runner's SPRT machinery was not
used to judge damping: these within-policy, identical-player runs measure
conversion only and their score/Elo is not a between-policy comparison.

| Ending | Start | Off | On |
|---|---|---|---|
| KBBK | central | mate, 9 | mate, 20 |
| KBBK | edge | mate, 35 | mate, 35 |
| KBBK | corner | mate, 4 | mate, 4 |
| KBBK | distant | mate, 19 | mate, 40 |
| KBBK | black_material | mate, 12 | mate, 41 |
| KBNK | central | fifty-move, 50 | fifty-move, 50 |
| KBNK | edge | fifty-move, 50 | insufficient material, 47 |
| KBNK | corner | mate, 5 | mate, 5 |
| KBNK | distant | fifty-move, 50 | fifty-move, 50 |
| KBNK | black_material | fifty-move, 50 | fifty-move, 50 |

Counts are stronger-side moves. Off and on each converted KBBK 5/5 and KBNK
1/5. Damping did not improve conversions in this sample and prolonged three
KBBK games. In the on/edge KBNK line the stronger side lost its reset-clock
winning status and ultimately its mating material. Keep this uncertainty and
negative diagnostic evidence; there is no baseline adoption or strength claim.

`summary.json` retains per-game outcomes, plies, TB hits and the first loss
of theoretical reset-clock winning status. That latter probe is diagnostic
at nonzero clocks, not arbitrary-clock exact rule50/DTZ knowledge. All forty
journals' checksums, moves and natural termination reasons were independently
verified with python-chess by `summarize.py`. `games.pgn` includes scores,
completed depth, nodes and TB hits at every ply. Raw checksum journals,
configs, manifests, runner status/results, console logs, input cases and
opening order are preserved. `receipt.json` pins executable, network, input
and WDL hashes, source, build flags and the bounded run contract. The local
binary and full recovery directories remain under `build/rule50-diagnostic/`.
`replay.py` reproduces fresh runs from the repository root and refuses existing
run directories through the runner; preserve existing evidence before a replay.

Implementation validation passed:

- Release and full-state-restoration engine suites, including signed static
  evals/clocks, raw scalar/accumulator parity, resets, mate precedence, raw
  callbacks/root leaves/interrupted retention and deeper reused/fresh TT checks.
- 68 targeted Python tests: real-WDL integration and disabled probing,
  UCI, training raw CSV/metadata, selfplay contracts, profiles and fastchess wrapper.
- `make selfplay-match-tests`: C++ match-statistics tests and 23 Python tests.
- State-validating start-position perft 4: 197,281; Kiwipete perft 3: 97,862.
- Linux scalar/AVX2 UCI and collector builds; Windows scalar/AVX2 UCI and
  collector cross-builds. Windows artifacts were built, not executed here.
- Both damping settings qualified on the diagnostic UCI binary; configuration
  resolution verified both timed and fixed-node preparation routes.

Test WDL integration uses a temporary five-file three-piece subset of the
installed tables because its fixtures explicitly test missing four-piece
classes. The conversion replay uses the full installed four-piece collection.
Validation logs and the additional route check are under `validation/`.
