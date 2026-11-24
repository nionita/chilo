# Search repetition and Barbarossa round 162

The search treats a second occurrence as a draw only when the earlier
occurrence is strictly below the search root. If it occurred at the root or
in the played game, the recursive search needs a third occurrence. Root
adjudication and Syzygy's root candidate classification still require three
occurrences. This matches [Stockfish 16's search rule](https://github.com/official-stockfish/Stockfish/blob/sf_16/src/position.cpp#L1081-L1091).

## Round 162

The position after the alternative `19.Be3 Ra8` had first occurred after
`17...Kc6` in the actual game. The old twofold shortcut returned zero
before searching that leaf. The earlier targeted trace let the search
continue and found that `...Rxe3` still refuted the alternative at Chilo's
scout bound. The new search rule therefore corrects a draw decision without
fixing the mistake on the separate `19.Rd1 Red7` line.

Replaying the exact game history with the same 17 preceding Chilo searches
at depth 2, the frozen engine and the new build both chose `19.Rd1`,
scored +755 cp for White and reported `19...Re4` in the PV. Cumulative nodes
increased from 250 to 261. Stockfish 16 graded `Rd1` at −169 cp with a
1M-node budget. This replay concerns search behavior on one position.

## Reproduction

Both new experiments started from `0789b41`, the SEE and QS correctness
stack used in the comparison. The control is the frozen
`chilo-qsfix-avx2` from `chilo-qsfix-vs-barbarossa-depth2-200pairs-20261124`.
The candidate used AVX2 with `-DCHILO_FUTILITY_MAX_DEPTH=0` and
`-DCHILO_RFP_ENABLED=0`, embedded g4t4, 64 MiB hash, and four-piece
DTZ/WDL. The full UCI transcript, candidate and control hashes, fixture
and replay script accompany the run in `build/round-162-replay/`.

```bash
make -j4 BUILD_DIR=build/repetition-nofut \
  EXTRA_CPPFLAGS='-DCHILO_FUTILITY_MAX_DEPTH=0 -DCHILO_RFP_ENABLED=0' \
  build/repetition-nofut/release-avx2/chilo
python3 build/round-162-replay/replay.py 162 build/round-162-repeat \
  --source build/round-162-replay/input.json
```

Release and state-validating search-entry tests passed, including real-history
twofold, a match at the root, mixed-history threefold, search-only twofold,
and synthetic null history. The state-validating engine suite and perft
passed at start position depth 4 (197,281) and Kiwipete depth 3 (97,862).
