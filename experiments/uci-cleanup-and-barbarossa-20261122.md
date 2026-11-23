# UCI cleanup and Barbarossa timed matches

## UCI cleanup

The shared-table DTZ+WDL adoption entered `develop` at `c168393`. That
revision exposed `SyzygyPath` and `SyzygyProbeLimit` alongside the historical
search policy selectors. The operator approved merging the cleanup from
`exp/uci-option-cleanup` (`5bc25d0`) into `develop` on 2026-11-23.

The cleanup fixes logarithmic quiet LMR, excludes all passed-pawn moves from
reductions, and keeps all quiescence promotions. Tablebase-enabled play uses
root DTZ with interior WDL fallback and shared TT keys. The training collector
retains its own WDL-only path. The retired UCI selectors are `LMR`,
`LMRPassedPawnPolicy`, `QSPromotions`, `SyzygyRootFilter`, and
`SyzygySearchPolicy`. Frozen runs retain their original engines and options.
The PV-after alternative remains selectable.

| Cleanup UCI option | Default | Accepted values |
|---|---|---|
| `Hash` | 24 MiB | Integers 1–1024 MiB |
| `LMRPVPolicy` | `subtract_one_before_clip` | `exclude`, `subtract_one_before_clip`, `subtract_one_after_clip` |
| `Rule50EvalDamping` | `false` | `true`, `false` |
| `SyzygyPath` | `<empty>` | Local tables path or `<empty>` |
| `SyzygyProbeLimit` | 4 | Integers 0–5 |

A valid hash-size change stops and joins the search before allocating and
replacing the TT. Repetition history and the current position are preserved.
Malformed values and allocation failure leave the previous table in effect.
For a 64 MiB GUI setup on this build, use `Hash=64` and configure
`SyzygyPath` for the Windows host. The earlier Windows binary
`chilo-0.8.0-syzygy-hash64-avx2.exe` was built from `c168393` with a
compile-time 64 MiB patch and embedded g4t4. Its local build receipt is under
`build/windows-syzygy-hash64-20261121/`. The cleanup Windows PE32+ AVX2
cross-build was verified on Linux. Windows GUI execution of the cleanup build
remains unverified.

### Cleanup qualification

Linux engine, state-validation, perft, UCI, profile preparation, fixed-depth
tool, selfplay and Syzygy checks passed. An allocation failure injected with
a process address-space limit left a warm 64 MiB TT intact.

The Linux AVX2 cleanup build matched the corresponding older `c168393`
binary in **56 fixed-node searches**. Each of four configurations (24 and
64 MiB, each with tables enabled and disabled) used ten fresh 48,000-node
searches and four consecutive searches of the round 559 replay with a warm
TT carried between steps. The comparison covered scores, PV, completed
depths, nodes, deterministic counters, root tablebase diagnostics and best
moves. Wall time and NPS were excluded. This is search parity evidence.

For each of the following fresh starts, send `ucinewgame`, the listed
position, and `go nodes 48000` in synchronous UCI mode.

<details>
<summary>Ten fixed-node positions</summary>

```text
position startpos
position startpos moves e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3
position fen r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1
position fen r3k2r/8/8/8/1P1P1P2/8/8/RNBQKBNR w KQkq - 0 1
position fen 8/8/8/8/4k3/R7/6K1/3q4 b - - 26 81
position fen 8/8/6p1/5P1p/8/4K2k/8/8 b - - 0 64
position fen r7/8/8/4k3/8/2K5/8/Q7 w - - 0 1
position fen 8/8/8/4k3/8/2K5/8/R7 w - - 0 1
position fen 1r5k/P7/8/8/8/8/8/7K w - - 0 1
position fen 7k/8/8/8/5K2/4N1R1/8/4r3 b - - 0 65 moves e1a1 e3d5 a1b1 f4f5 b1e1 d5f6
```

</details>

The round 559 sequence starts from
`7k/8/8/8/5K2/4N1R1/8/4r3 b - - 0 65`. Start a new game once before the
sequence and apply each prefix to that same starting FEN.

| Move prefix | Node cap |
|---|---:|
| Empty | 242,554 |
| `e1a1 e3d5` | 385,731 |
| `e1a1 e3d5 a1b1 f4f5` | 399,795 |
| `e1a1 e3d5 a1b1 f4f5 b1e1 d5f6` | 371,164 |

## 16-game match, November 21

Chilo from `c168393` used embedded g4t4, the adopted PV-before profile,
the 64 MiB compile-time hash patch, and four-piece DTZ+WDL. Barbarossa
`0.9.0-r90e` used `Hash=64`. The match used 60+1, eight color-swapped
opening pairs, two concurrent games, seed `20261121`, and no adjudication.
It finished in **35:51**. Chilo scored **4/16** (2 wins, 10 losses, 4 draws,
−190.85 ±121.75 Elo as reported by fastchess).

PGN move comments give mean completed depths of **14.35** for Chilo
(1,276 moves) and **16.10** for Barbarossa (1,282 moves). Chilo reported
positive `tbhits` on 595 moves, at least once in all 16 games. These are
recorded search hits, and the opponent comparison measures the two engines
under their respective settings. The 47 rows in `chilo-eval-drops.tsv`
flag candidate decisions for replay. Attribution to a specific move
requires replay under controlled conditions.

Original evidence directory
`/home/nicu/Sources/chilo/build/barbarossa-r90e-vs-chilo-syzygy-20261121/`
contains the receipt, launcher log, PGN and the eval-drop report.

| File | SHA-256 |
|---|---|
| `match-receipt.json` | `e2731ba56f823622ec6ded5c68c9ec2bb22a56409521f059b3d0a78658cff087` |
| `run/games.pgn` | `2067718e88747ce62901524e7dab866fe03b1e7b6a3238e3abfcbf12c7f9d7e5` |
| `chilo-eval-drops.tsv` | `87c7c6d53cef8e4a263f1a0c07e30782b5c1693512fc881d3d60b90b71e7a204` |

## 400-game match, November 22–23

Chilo-cleanup (`5bc25d0`) played the same Barbarossa `0.9.0-r90e` binary
at 60+1, with two concurrent games, 64 MiB hash per engine and no
adjudication. Chilo used its embedded g4t4 net, search defaults,
`SyzygyPath=/home/nicu/Tune/syzygy/3-5-piece` and the default four-piece
limit. Fastchess sampled `openings.epd` with seed `20261122`.

The fixed-length match finished all 400 games (200 color-swapped pairs) on
November 23 in **13:46:49**, with all PGN terminations marked normal.
The saved log, PGN and autosave agree on the result.

| Metric | Chilo vs Barbarossa |
|---|---:|
| Score | 149.5/400 (37.38%) |
| Wins / losses / draws | 79 / 180 / 141 |
| Elo | −89.67 ±27.52 |
| Normalized Elo | −116.20 ±34.05 |
| LOS | 0.00% |
| Pentanomial (0–2) | `[42, 58, 65, 29, 6]` |
| Fastchess DrawRatio | 32.50% |
| Game draw rate | 35.25% |
| PairsRatio | 0.35 |
| WL/DD Ratio | 1.41 |

The run is accessible at
`~/fastchess/matches/chilo-cleanup-vs-barbarossa-60plus1-400-20261122/`.
This is a link to the original
`/home/nicu/Sources/chilo/build/chilo-cleanup-vs-barbarossa-60plus1-400-20261122/`
directory used in the saved resume paths.

| File | SHA-256 |
|---|---|
| `match-receipt.json` | `0e00bdbcc26c397136a0b196ff679e0eda3781c65efa18fbc3ec484b865aef93` |
| `launcher.log` | `c858a3977e0a7b1cf885c006b4426516f311d1f9d6865d1bb20e68dcad9de187` |
| `run/games.pgn` | `15c2d82802a0a4756b4c67c2e9bd0f6f86aa882a09415ea702c294cd1575e3cf` |
| `run/fastchess_state.json` | `45100ad2d5cf8e09cf851f5472b4498032413103ba898b548e5fd33014375413` |

The 400 games exercise the simplified UCI build at `Hash=64` and measure
its performance against Barbarossa. Estimating the cleanup's Elo effect
would require a matched comparison between the pre-cleanup and cleanup
Chilo builds. The adopted tablebase policy's matched-control evidence is
in the [four-piece adoption record](syzygy-01-dtz-wdl-shared-tt4.md).
