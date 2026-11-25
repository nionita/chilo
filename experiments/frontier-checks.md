# Frontier QS checks and check extensions

The two switches are independent and both are disabled by default.

- `--qs-frontier-checks` searches legal checks at the first QS node where
  the side to move is out of check. The allowance survives any initial
  mandatory evasions and is spent at the first such node on each line.
  At that node checking moves, including checking captures, bypass QS SEE
  and delta pruning. Ordinary alpha-beta cutoffs still apply.
- `--check-extensions` adds one regular search ply at an in-check node,
  including at nominal depth zero and at a checked root. An evasion starts
  with the same remaining depth the checked node had before extension, and
  existing regular-search reductions can apply. The experimental budget is
  two extensions per line, bounded by the PV stack. The two policies and
  remaining extension budget participate in the transposition key when
  enabled.

## Round 193 at depth 2

After `20...Nf8 21.Qc4+ Kh8`, `22.Nf7+` is a quiet check that starts the
smothered-mate sequence. The first QS node after `Qc4+` is checked, so
allowing extra moves only on the first physical QS ply would miss it.
A check extension alone still leaves `Nf7+` outside the ordinary QS
move set on this line.

| Options | Chilo move | Chilo score (Black) | Nodes | Extensions | Frontier checks searched |
|---|---|---:|---:|---:|---:|
| Both off | `20...Nf8` | +406 | 367 | 0 | 0 |
| Frontier checks | `20...Rf8` | +369 | 1,166 | 0 | 178 |
| Check extensions | `20...Nf8` | +406 | 423 | 18 | 0 |
| Both | `20...Rf8` | +369 | 1,215 | 36 | 181 |

Counters and nodes are cumulative through depth 2. Both-off matched the frozen
control on best move, score, PV and node count at both depths for all 20
searches, including the warm-up. Stockfish 16 found mate against Black in 7
after `...Nf8` at both 200k and 1M nodes. After `...Rf8` it scored Black +238
and +254 cp respectively. Frontier checks rescued the move in this replay
and took 3.18 times as many nodes. Neither timing nor playing strength was
measured.

## Reproduction

This branch starts at the same SEE/QS-corrected `0789b41` as the match
replay, independently of the repetition change. The replay kept the exact
PGN prefix and the 19 preceding Chilo searches. All configurations used
embedded g4t4, 64 MiB hash, four-piece DTZ/WDL, and the frozen match's
disabled futility and RFP.

```bash
make -j4 BUILD_DIR=build/checks-nofut \
  EXTRA_CPPFLAGS='-DCHILO_FUTILITY_MAX_DEPTH=0 -DCHILO_RFP_ENABLED=0' \
  build/checks-nofut/release-avx2/chilo
python3 build/round-193-replay/replay.py 193 build/round-193-repeat \
  --source build/round-193-replay/input.json
```

The replay directory also contains UCI transcripts, binary hashes and
same-history Stockfish grades. The state-validating UCI build reproduced
all 20 both-on AVX2 searches. Release and state-validating search-entry
tests, the state-validating engine suite, and perft all passed. Perft
counted 197,281 nodes at start position depth 4 and 97,862 at Kiwipete
depth 3. The search-entry tests exercise the knight check from round 193,
discovered and castling checks, initial QS evasions, and the extension
at a checked root and at nominal depth zero.
