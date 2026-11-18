# Syzygy WDL root filtering diagnostics

This opt-in experiment starts from `2ca9942`, the same interior WDL search
used for the timed endgame match. Enable it with
`setoption name SyzygyRootFilter value true`, a configured `SyzygyPath`, and
the desired `SyzygyProbeLimit`. The UCI playing search reports the root status
and move ranks before `bestmove`. Outcome classes are +1 (win), 0 (draw) and
−1 (loss). The theoretical label and any immediate rule override are
reported separately. A nonzero root clock does not make the table ranking
clock aware.

The results use PV-before, spsa150b, legacy NMP, RFP off, the frozen g4t4 net
and a four-piece probe limit. The old match engine and new engine were both
Linux AVX2. Engine, network and table manifest hashes are in `results.json`.
The script retains original move history for round 1257.

| Position | Root filtering result |
|---|---|
| Round 752 | Five winning moves admitted. `Kd4` excluded, `Rf6` admitted, and `Rh6` selected at 480k nodes. The reversed colors and one-node fallback also preserve the winning class. |
| Round 1257 | Both `...Qe2+` and `...Qd2+` admitted at clock 26. The engine still selects `...Qe2+` at depth 13 and +372 cp. |
| Draw, loss, and immediate outcomes | A draw-preserving move is selected over a loss. All theoretical losses remain available when no better result is known. Mate takes precedence at clock 100. The second occurrence retains its theoretical rank, and the third is treated as a draw. |
| Missing coverage | Both the uncovered five-piece position and the four-piece position with missing material tables retain all legal choices. |
| Move mapping | All underpromotions and en passant map to Chilo's legal moves. Python-chess agrees with all 127 theoretical move labels in the fixtures. WDL-only inputs yield identical rankings in the checked cases. |

The disabled root filter reproduces the frozen engine's fixed-node output
in three positions after removing timing fields. Release and state-validating
search-entry checks with real tables cover caller restriction, all-root
analysis, leaf collection, filtered TT writes, a warm interrupted search,
and board and history restoration. The validating engine suite and perft
also passed, including start position depth four (197,281) and Kiwipete
depth three (97,862). These fixtures establish behavior, with conversion
and playing strength still to be measured in games.

## Reproduce

Use an AVX2 profile build with the settings above and Python with
`python-chess` installed:

```sh
run="$HOME/Tune/futility/syzygy-wdl4-endgames-timed-20261118"
python experiments/evidence/syzygy-wdl-root-filter/check.py \
  --engine build/wdl-root-filter/release-avx2/chilo \
  --reference-engine "$run"/engines/*/chilo --weights "$run/weights.bin" \
  --tables "$HOME/Tune/syzygy/3-5-piece"
CHILO_SYZYGY_PATH="$HOME/Tune/syzygy/3-5-piece" make search-entry-tests
```
