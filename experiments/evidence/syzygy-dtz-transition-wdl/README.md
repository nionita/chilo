# Root DTZ with legacy WDL on transition searches

The implementation at `a5ac002` adds UCI
`SyzygySearchPolicy=root_dtz_wdl` on top of `9c4c0a1`.
A complete DTZ ranking uses the same root filter and ordinary NNUE search
as `root_dtz`. When the playing root lacks a complete ranking, the whole
caller-allowed set is searched using the original interior WDL bounds and
cutoffs. Uncovered material, missing DTZ and the ambiguous clock boundary
all take this path. The mode uses legacy clock and null-state TT keys only
on WDL fallback and clears the cache when switching between WDL and NNUE.
The standard rule checks, analysis bypass and default policy are preserved.
The UCI root report includes `interior_wdl 0` or `interior_wdl 1`.

## Fixtures

All replays use the same PV-before, g4t4, spsa150b, legacy NMP, RFP-off
AVX2 build at 480,000 nodes. The probe limit is four.

- Rounds 752 and 1257 matched the DTZ-only control through every iteration
  apart from timing. Neither policy probed interior nodes at these ranked
  roots.
- Missing DTZ, the ambiguous clock boundary and uncovered material matched
  legacy WDL search. With tables disabled the new policy matched NNUE.
- On the five-piece pawn ending `8/8/6p1/5P1p/8/4K2k/8/8 b - - 0 64`, both
  engines chose `...gxf5`. The capture is a verified four-piece win.
  The combined policy returned the +28000 win bound with 1,067 cutoffs.
  DTZ alone reported +820 cp and made no interior probe.
- In the rook ending after `Kf3`, `...Kxf5` cooperates by entering a verified
  win for White. Black can draw with `...Rxg6`. The combined policy chose
  `...Rxg6` and scored the root as drawn.

## Transition sample

The sample contains 50 five-piece and 50 six-piece starts from the saved
endgame book, using seed 20261119. All were above the four-piece root limit.
The experiment changed the root move in **35 of 100** cases. Interior WDL
produced cutoffs in all 100 combined-policy searches and none of the
DTZ-only searches.

| First covered position in the reported PV | DTZ alone | DTZ with transition WDL |
|---|---:|---:|
| Clock-zero win for root side | 12 | 13 |
| Clock-zero draw | 21 | 27 |
| Clock-zero loss for root side | 8 | 3 |
| No covered position in reported PV | 59 | 57 |

These labels describe the first covered position in each reported line,
from the root player's perspective. They are clock-zero labels. They do
not prove the outcome is forced at the playing root or that the line will
occur in a game. WDL cutoffs can also shorten the reported PV. Median
completed depth was 15 with DTZ alone and 14 with transition WDL. Summed
completed search time was 28.47 and 28.62 seconds respectively in the local
run. These measurements describe search behavior, with conversion and
playing strength still to be measured.

Release and state-validating search-entry checks passed with real tables.
They cover warm TT switches in both directions, reuse on consecutive
fallback roots, restrictions, analysis and disabled tables. The engine
regression suite and both standard perft fixtures passed. The previous
DTZ fixture suite still agrees with all 70 independently checked distances.

## Reproduce

Use the AVX2 PV-before profile build above and Python with python-chess:

```sh
run="$HOME/Tune/futility/syzygy-wdl4-endgames-timed-20261118"
python experiments/evidence/syzygy-dtz-transition-wdl/replay.py \
  --engine build/dtz-transition/release-avx2/chilo \
  --weights "$run/weights.bin" --tables "$HOME/Tune/syzygy/3-5-piece" \
  --book "$HOME/Tune/syzygy/endgame-book-20261118/selected.json"
CHILO_SYZYGY_PATH="$HOME/Tune/syzygy/3-5-piece" make search-entry-tests
```
