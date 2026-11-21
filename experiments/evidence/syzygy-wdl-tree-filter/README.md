# WDL class filtering with NNUE scores

The implementation at `a2d62c0` adds these UCI policies:

| `SyzygySearchPolicy` | Playing behavior |
|---|---|
| `legacy` (default) | Original WDL score bounds and cutoffs. `SyzygyRootFilter` remains a separate option. |
| `root_nnue` | Rank and filter the playing root. Search below it with NNUE and ordinary pruning. |
| `tree_nnue` | Also rank covered main-search nodes for both players, including scout searches. Use NNUE scores throughout. |

The NNUE policies have no WDL score cutoffs, including in quiescence.
Successful tree rankings skip null move and reverse futility at that node.
They preserve PVS, LMR and per-move futility among admitted moves. Incomplete
rankings fall back to normal search. Terminal and repetition checks precede
ranking. The root uses the playing threefold rule, and interior nodes use
the existing recursive twofold convention. A WDL class at a nonzero
halfmove clock is theoretical. TT keys for the two NNUE policies distinguish
the policy, clock and reversible history. Analysis and training calls
retain their established behavior.

## Fixed-node replay

The 31 positions are the 30 initial divergences from the fifty-move cases,
plus the later round 752 position after `...Kxa5`. The replay uses 480,000
nodes per search, fresh AVX2 processes, g4t4, PV-before, spsa150b, legacy NMP,
RFP off, and four-piece WDL. Policy order alternates between positions.
The profile, case history, hashes, final completed iteration fields, and
independent clock-zero DTZ annotations are in the replay script and ledger.
Elapsed times describe the local run through the last completed iterations.

| Position | Root filter + NNUE | Tree filter + NNUE |
|---|---|---|
| Round 752 after `...Kxa5` | `Rf6`, depth 12, +24 cp, child DTZ 9 | `Rf6`, depth 14, +289 cp, child DTZ 9 |
| Round 1257 at clock 26 | `...Qd2+`, depth 11, +338 cp, child DTZ 12 | `...Qd2+`, depth 10, +351 cp, child DTZ 12 |

Both moves in round 1257 remained admitted. The old root filter with
legacy WDL cutoffs chose `...Qe2+` with child DTZ 24. Removing interior
WDL score cutoffs was enough to change that choice. The tree filter did
not change it further.

Across the 31 positions, the tree filter changed 14 root moves. It completed
2,038,243 interior rankings and excluded 3,777,178 moves. Summed search time
was 29.65 seconds, compared with 7.09 seconds for the root filter alone
(4.18×). Median completed depth was 11 versus 12. These selected positions
and fixed-node runs do not establish conversion or playing strength.

## Validation and reproduction

The node replay checks that the two NNUE policies admit the same root
moves and produce zero WDL score cutoffs. It also checks deterministic
legacy parity in rounds 752 and 1257 with the root filter off and on against
the binary from `863b163`. The partial-table fixture fell back to all 16
root moves and recorded 452 incomplete interior rankings without a WDL
cutoff. The original root fixture suite cross-checked 127 ranks and verified
the default against the frozen match binary.

Search-entry tests with real tables passed in release and state-validating
builds. They cover the drawing defense in PV and scout search, reuse with
the same history and isolation across histories and policies, interruption,
mate at clock 100, stalemate, and repetition. The state-validating engine
suite and perft passed, including start-position depth four (197,281) and
Kiwipete depth three (97,862).

Build both AVX2 binaries with the profile settings above. With python-chess
installed, run:

```sh
run="$HOME/Tune/futility/syzygy-wdl4-endgames-timed-20261118"
python experiments/evidence/syzygy-wdl-tree-filter/replay.py \
  --engine build/wdl-tree-filter/release-avx2/chilo \
  --reference-engine /tmp/chilo-wdl-root-filter/build/wdl-root-filter/release-avx2/chilo \
  --weights "$run/weights.bin" --tables "$HOME/Tune/syzygy/3-5-piece"
CHILO_SYZYGY_PATH="$HOME/Tune/syzygy/3-5-piece" make search-entry-tests
```

The later [root-only TT fix](../syzygy-root-nnue-tt/README.md) restores ordinary
interior reuse in `root_nnue`. The results above retain their original TT
policy and describe the original build.
