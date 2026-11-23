# Syzygy WDL experiments and findings

This is the November 18 investigation of standalone WDL score bounds and
the sibling tie-break. The later [shared-TT DTZ+WDL policy](syzygy-01-dtz-wdl-shared-tt4.md)
was tested and adopted separately. Its round 559 example records a loss of a
theoretical draw in a matched-node replay.

Four-piece WDL search lost **4.45 ± 1.60 Elo** to the same PV-before engine
with probing disabled over **3,358 games at 10+0.1** on the endgame book.
Direct probe checks agreed with an independent implementation. Search timing
did not show an overall slowdown. The game replays exposed losses of progress
and of theoretical wins. The NNUE sibling tie-break changed thousands of
internal choices and none of the root decisions on the 30 diagnostic starts.
The working baseline at that checkpoint kept standalone WDL and the tie-break disabled.

## What we tested

Chilo uses the bundled Fathom WDL reader. Its current search probe requires a
zero halfmove clock, no castling rights, and available tables within the piece
limit, counting both kings. Missing tables fall back to ordinary search.
WDL draws, cursed wins and blessed losses return zero. An unconditional win
or loss supplies a bound of +28000 or −28000. The bound can cut immediately
if it settles the search window. Otherwise search continues and its
result is clamped to the bound. Direct probe cutoffs carry no ordinary NNUE
training leaf. The search retains mate handling, repetition and the actual
fifty-move clock. [Implementation and verification](syzygy-wdl.md)

The combined local directory, `~/Tune/syzygy/3-5-piece`, contains 50 WDL and
38 DTZ files with a checksum manifest. It includes the available partial
five-piece set. The measured comparison used limit 4 versus limit 0. The
five-piece files and DTZ data were outside the measured search policy.

## Early endgame diagnostics

- The capture-to-KRK fixture and its color reversal chose the winning capture
  with WDL enabled and disabled. WDL supplied the known-win bound where the
  net scored a material advantage. These fixtures exercise the transition
  into a won ending. The original GUI failure was not reproduced.
  [KRK transition evidence](evidence/krk-transition-ab-20261117/README.md)
- At 120k nodes/move, the ten fixed conversion starts gave **KBBK 5/5** actual
  mates with WDL versus **3/5** in the earlier no-WDL run. **KBNK was 1/5** in
  both runs. Four WDL KBNK lines retained a winning clock-zero label while
  running out of moves. The no-WDL comparison used an earlier engine
  revision. [Four-piece conversion evidence](evidence/syzygy-4p-conversion-20261117/README.md)
- Fifty-move evaluation damping at divisor 200 gave **KBBK 5/5 and KBNK 1/5**
  both on and off in the ten-start replay. Damping prolonged three KBBK
  lines and changed one KBNK draw reason. It did not improve conversion on
  those starts. The later 60-game native selfplay matrix qualified recovery
  and search behavior. [Damping experiment](rule50-eval-damping.md) ·
  [Selfplay smoke evidence](evidence/search-selfplay-smoke-20261117/)

## Timed comparisons

Both sides used the same AVX2 engine from `2ca9942`, PV-before LMR, g4t4,
spsa150b, legacy NMP and RFP off. Both runs used two parallel games at 10+0.1,
with tablebase adjudication disabled. The regular opening run retained the
standard score and move-limit adjudication. The endgame match used natural
results without those rules.

| Run | Result |
|---|---|
| Regular opening book, normalized SPRT [0,2], alpha/beta .05 | Stopped by the operator after 118 games. WDL scored 50.85% (46 wins, 28 draws, 44 losses), about +5.9 Elo with a rough 95% interval of −53 to +65. The last periodic LLR was +0.03. 62 games reported probe hits. There was no SPRT decision. |
| Endgame book, fixed 1,679 color reversed pairs, natural game endings | WDL scored 49.36% (444 wins, 2,427 draws, 487 losses), −4.45 ± 1.60 Elo and −32.77 ± 11.75 normalized Elo. Pentanomial counts were [1, 50, 1619, 9, 0]. Wall time was 4:25:36. |

The endgame book was selected from 6,000 positions scored at 12k nodes with
PV-before and WDL off. The source was the completed 8,248-game PV-before PGN.
The final book uses at most one position per source game and preserves the
halfmove clock. It contains 1,297 starts within ±300 cp and 382 between 300
and 500 cp in absolute value. All starts have at most three pieces per side.
Five- and six-piece starts have a legal capture; 316 can go directly from
five to four pieces. Of the 1,001 conversion starts, 761 were tablebase draws
and 240 were decisive at clock zero. This is a deliberately endgame-heavy book.

| Starts | Pairs favoring WDL on | Pairs favoring WDL off | Tied pairs |
|---|---:|---:|---:|
| 3–4 pieces | 0 | 16 | 985 |
| 5–6 pieces | 9 | 35 | 634 |
| Total | 9 | 51 | 1,619 |

On 240 decisive clock-zero conversion starts, the stronger side won 217
games with WDL and 226 without. All 60 pairs that separated the engines had
probe hits. In 30 pairs favoring the control, WDL drew by the fifty-move rule
from the same color the control converted. The PGN counts and color reversed
pairs agree with the final fastchess state.

## Why did WDL lose?

**Lookup cost.** WDL adds legal move generation before the probe, but it can
save work by cutting off search. In a matched 100-start diagnostic at 120k
nodes, WDL used about 7% less total search wall time. Six-piece starts were
an exception, taking about 3% longer with about 4% lower NPS. In the timed
PGN the median first-move NPS difference across the same 1,679 starts was
+2.6% with WDL. Probe cutoffs change the search tree, so these are net search
measurements rather than an isolated lookup benchmark. They provide little
support for a general slowdown explaining the result.

**Correctness and move choice.** Chilo and python-chess agreed on all 288
eligible positions checked from the 30 fifty-move cases and nearby capture
and pawn alternatives. At 480k nodes the original WDL toggle changed the
preferred move in 24 first-divergence positions and reproduced both played
moves in 12. In seven WDL games the stronger side's final phase retained a
clock-zero winning label throughout. Other games gave up a theoretical win
or ended outside four-piece coverage.

- **Round 1257.** WDL selected `...Qe2+` and the control selected `...Qd2+`.
  Both children had a clock-zero winning label for the queen side, with
  DTZ 24 and 12 plies respectively. The WDL game reached clock 100 with the
  reset-clock win label intact. At depth 13 the scout result for `...Qd2+`
  equaled alpha, +372 cp. This was a bound and did not establish an equal
  exact root score or prove that move order alone decided the game.
- **Round 909.** The 480k replay reproduced `Rh3+` with WDL and `Rxc3` without.
  Both principal variations reached a four-piece win. The first covered
  positions had DTZ 20 and 1 respectively. The WDL game then lost the
  theoretical win and drew.

A correct WDL answer can certify a line without ranking equally winning
continuations by progress. After a quiet move advances the clock, Chilo may
lose direct probe coverage and has to find a winning plan again. These
mechanisms fit the replays. The sample does not quantify their separate
effects, and probe parity does not prove every aspect of search integration.

## NNUE sibling tie-break

A temporary round 1257 trace found 2,088 distinct positions whose first
observed child-loss probe supported a winning move. A one-ply sibling
simulation found 201 positions with multiple immediately certified wins.
In 96 of those, raw NNUE preferred a different move.

The selectable implementation marks a direct child-loss cutoff and lets
its alpha-beta parent check the remaining siblings. It uses raw NNUE to rank
siblings certified to give the same outcome. This changes the retained move
while preserving the bound. The feature is off by default. The focused
fixtures, state validation and perft passed, and the disabled and NNUE-only
controls matched the frozen engine on the replay set.

Across 30 starts at 480k nodes the experiment logged 39,358 extra sibling
probes and 7,271 internal cutoff move replacements. All 30 retained the
same root move, PV, score and completed depth. Round 1257 still chose
`...Qe2+` despite 568 internal replacements. This version did not recover
the observed root decisions. The implementation, replay script and raw
results are preserved under the tag `evidence/wdl-nnue-sibling-tiebreak`
(`e39bc83`). To read the evidence index:

```bash
git show evidence/wdl-nnue-sibling-tiebreak:experiments/evidence/wdl-nnue-sibling-tiebreak/README.md
```

We also discussed a root WDL guard, move ordering and pruning hints, and
using NNUE alongside a cutoff bound. Those are alternative designs with
no measured strength result here. A clock-aware WDL plus DTZ policy would
directly test whether distinguishing progress among equivalent outcomes
helps these failures. See the later [DTZ+WDL comparisons](syzygy-01-dtz-wdl-shared-tt4.md).

## Evidence locations

- Stopped SPRT, including PGN and autosave:
  `~/Tune/futility/syzygy-wdl4-vs-off-timed-20261118/`.
- Completed endgame match and frozen receipt:
  `~/Tune/futility/syzygy-wdl4-endgames-timed-20261118/`.
- Book, selection ledger and checksum manifest:
  `~/Tune/syzygy/endgame-book-20261118/`.
- Temporary local diagnostics from the investigation:
  `/tmp/chilo-wdl-speed-20261118/`,
  `/tmp/chilo-wdl-divergence-20261118/`, and
  `/tmp/chilo-wdl-trace-1257/`. The findings above record their key results.
