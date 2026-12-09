# Remaining-depth scaling for logarithmic quiet LMR

## Candidate

Use `develop` at `034b480` as the starting checkpoint, with the embedded
g4t4 network, the spsa150b futility margins, and PV-before. The variable
under test is the nominal reduction of an eligible quiet move.

Let `w` be the current zero-based quiet index and `d` the remaining depth at
the parent. Round once, after multiplying:

```text
R(w,d) = round(5.5 * ln(1 + w/25) * (1 + coefficient * max(0, log2(d/anchor))))
```

For coefficient 0.40 and anchor 8, the factor is 1 through depth 8, 1.40 at 16 and 1.80 at 32.
Multiplying keeps the depth effect proportional to move order and preserves
zero reduction at index zero. For example, moving from the initial
coefficient of 0.25 to 0.40 raises the nominal reduction from 5 to 6 at
`w=40, d=9`, from 6 to 7 at `w=48, d=10`, and from 5 to 6 at
`w=32, d=12`. Eligibility, the PV policy, clipping to a minimum child
depth of one, and the full-depth re-search condition use the existing rules.

The 60+1 Barbarossa PGN records a root-depth median of 14 for Chilo. During
Chilo's losses, 22.7% of its annotated moves completed at least root depth 16
and 13.4% completed at least root depth 17. An interior remaining depth of 16
first becomes available during root iteration 17.

Set the coefficient and denominator with `--lmr-depth-coefficient` and
`--lmr-depth-anchor` when launching the engine. The coefficient defaults to
zero, which selects the control, and the anchor defaults to 8. Both
arguments accept finite numbers. The coefficient must be nonnegative
and the anchor positive. The engine builds the lookup table once per
configuration and reports active values in its LMR diagnostics. Use
different startup arguments on the same binary for a paired UCI match.

## Local checks for 0.25 and 0.40

The original 0.25 candidate is preserved at `7148fb2`.

The control engine suite, candidate state-validating engine suite, and
candidate release and state-validating search-entry suites passed. The LMR
tests cover all quiet indices, remaining depths 3–64, and the existing PV
policies. State-validating perft returned 197,281 nodes at depth 4 from the
starting position and 97,862 at depth 3 from Kiwipete.

Eight targeted Barbarossa positions matched exactly through root depth 9.
The first child at that root depth has remaining depth 8, so the new table
is inactive throughout. Completions, PVs, scores, nodes, and deterministic
counters matched. The cold fixed-node repeat used the original PGN
node counts and reconstructed the full game history. Both AVX2 builds
used the embedded g4t4, 64 MiB Hash and four-piece Syzygy. The candidate
reached one additional completed ply in rounds 52 and 79, and the root
choice stayed the same in all eight positions. These targeted replays
establish activation and describe changes in search work. Playing strength
is still unmeasured.

The binaries and raw comparisons are in
`build/lmr-depth-scaling-20261123/` in the main workspace. The
`diagnostic.json` file pins their hashes, the position source, settings,
and individual measurements.

The 0.40 build passed the state-validating engine and perft suites and both
search-entry suites. It matched the control and 0.25 builds exactly through
root depth 9 on the same eight positions. At the original node budgets it
kept the same eight root moves. It completed depth 13 in round 151, where
the control and 0.25 both completed depth 12. It kept the extra completed
ply seen with 0.25 in rounds 52 and 79. Its binary and paired results are in
`build/lmr-depth-scaling-040-20261123/`.

## CLI parameter screen

One AVX2 build screened six coefficient/anchor pairs on 24 development
positions from 24 distinct Barbarossa opening pairs. A further 24 opening
pairs were held out from parameter selection. Each split had eight early,
eight middle and eight late positions, sampled with seed 20261123.
The source PGN supplied the starting FEN, full played history, and original
Chilo node counts. Opening pairs from the tactical replay cases and controls
were excluded. Each visit used a fresh process, 64 MiB Hash, embedded g4t4,
and four-piece Syzygy. Fixed-depth searches all completed depth 13.

Rank by total nodes to depth 13 among settings with at least 20 of 24
baseline root moves and positive node savings. Report node totals for the
whole split and for the subset where the root move agrees. The latter
subset can differ between settings.

| Coefficient / anchor | Development root agreement | All nodes vs control | Nodes on agreeing moves |
|---|---:|---:|---:|
| 0.25 / 8 | 18/24 | −4.0% | −3.1% |
| 0.40 / 8 | 21/24 | −1.3% | −0.5% |
| 0.55 / 8 | 21/24 | −4.4% | −5.2% |
| 0.25 / 6 | 17/24 | −4.1% | −0.4% |
| 0.40 / 6 | 18/24 | −7.2% | −2.0% |
| 0.40 / 10 | 22/24 | −3.8% | −2.7% |

The rule advanced 0.55 / 8 and 0.40 / 10 to the holdout. In addition to
depth 13, they ran at each position's original PGN node cap, matching
that cap across all three configurations.

| Coefficient / anchor | Depth-13 agreement | All nodes vs control | Nodes on agreeing moves | At matched nodes | Root agreement at matched nodes |
|---|---:|---:|---:|---|---:|
| 0.55 / 8 | 17/24 | −4.7% | +3.5% | 5 deeper, 3 shallower | 19/24 |
| 0.40 / 10 | 22/24 | +3.1% | −1.7% | 2 deeper, 1 shallower | 23/24 |

Keep **0.40 / 10** as the next experimental pair if root-move stability
is the priority. Its node saving among agreeing moves was small and the
all-position saving did not replicate. Neither pair reduced total nodes
while keeping at least 20 of 24 baseline moves on the holdout. The screen
measures search work and move agreement. Playing strength remains unmeasured.

The inputs, raw results and runner are in `build/lmr-depth-cli-20261123/`.
The final CLI build reproduced all 144 held-out searches exactly. Its hash
and results are in `verified-holdout.json`. The previous frozen control, 0.25 / 8 and 0.40 / 8 results matched the CLI
build across 48 replays. Invalid numeric startup arguments were rejected.
Engine, search-entry, UCI and state-validating perft checks passed.

## 60+1 against Barbarossa

The two candidates played 16 games each on the same eight openings and
colors (seed `1903753307`). The 0.40 / 10 profile scored **7/16**
(4 wins, 6 losses, 6 draws). The 0.55 / 8 profile scored **5/16**
(3 wins, 9 losses, 4 draws). Both runs ended normally.

The profiles' mean PGN depths were 14.81 and 15.15. On 46 turns with the
same complete game history they were 12.11 and 12.15. The stronger
scaling was deeper eight times and shallower five times. Above 12 pieces
the means were 13.09 and 12.81, with Barbarossa at 14.83 and 14.31,
respectively. The higher overall mean from 0.55 / 8 does not establish a
depth gain on matching positions.

A reference screen of 941 eligible Chilo turns in the 15 losses retained
seven errors at 100k and 500k Stockfish nodes. Six remained above the same
threshold at 2M. In round 4 with White and round 6 with White, both
profiles and the no-scaling control still selected the game error at 4×
the original node budget. Their PVs ended in twofold repetition even
though Barbarossa had a stronger continuation. With the same budget rooted
after `17.Nb5`, all three chose `...g5` and scored Chilo −208 cp.
Rooting after `14.Be3` in round 6 gave Chilo −502. In round 8 with White,
all three reached depth 14 at the same raised node cap. The 0.40 / 10
profile found `Nd3`, the control found `Qe2`, and 0.55 / 8 retained
`Nc2`. The 2M reference valued those choices at −112, −67 and −204 cp.

Keep 0.40 / 10 as the better of these two candidates for further testing
on this evidence. There was no timed control on this book, and the match
sample is too small to estimate an Elo gain. The game replays identify
opponent deviations from optimistic draw lines for follow-up.

The separate PGNs and receipts are under
`~/fastchess/matches/lmr-depth-barbarossa-60plus1-8pairs-20261123/`.
The detailed report, PGN depth counts, reference screening, and same-history
replays are under `build/lmr-depth-barbarossa-mini-analysis-20261123/`
in the main workspace.

## Three-way 60+1 pilot

All three profiles used the same executable from `855b96c`, embedded g4t4,
64 MiB Hash, four-piece Syzygy and one engine thread. Each pairing played
the same eight freshly drawn starts with colors swapped (seed `119657956`),
with two concurrent games and sequential pairings. All 48 games finished
normally. The PGNs, opening order, args, autosaves and hashes were verified.

| First profile vs second | First score | Wins / losses / draws | Mean reported depths, first / second |
|---|---:|---:|---:|
| 0.40 / 10 vs scaling off | 8/16 (50.0%) | 4 / 4 / 8 | 15.75 / 15.43 |
| 0.55 / 8 vs scaling off | 7.5/16 (46.9%) | 4 / 5 / 7 | 14.71 / 14.80 |
| 0.40 / 10 vs 0.55 / 8 | 8.5/16 (53.1%) | 5 / 4 / 7 | 14.42 / 14.28 |

Scaling off and 0.40 / 10 tied on 16.5/32 overall. The 0.55 / 8 profile
scored 15/32. The two differences were half a point apiece in games
sharing the same small book. The pilot leaves both the possible gain from
0.40 / 10 and the possible penalty from 0.55 / 8 unresolved. Mean reported
depths include positions that diverged during play. Retain scaling off as
the baseline and 0.40 / 10 as the candidate for a larger matched test.

The separate PGNs, autosaves, receipts and final standings are under
`~/fastchess/matches/lmr-depth-round-robin-60plus1-8pairs-20261123/`.

## 200-pair direct test at 60+1

The fixed-length match from November 23–24 compared 0.40 / 10 against
depth scaling off. Both used the same AVX2 executable from `855b96c`,
embedded g4t4, 64 MiB Hash, four-piece Syzygy, one thread per engine and
two concurrent games. Seed `1781870033` selected 200 fresh color-swapped
openings. All 400 games terminated normally. The match finished at its
game cap in 12:15:47.

The candidate scored **197/400 (49.25%)**, with 105 wins, 111 losses and
184 draws. Fastchess reported **−5.21 ±23.87 Elo** and
**−7.45 ±34.05 normalized Elo**, with pentanomial `[15, 46, 79, 50, 10]`.
The result is inconclusive. Depth scaling off remains the baseline.

The candidate and control averaged 15.18 and 15.13 completed root plies
respectively (median 14 for both). Above 12 pieces the means were 13.24
and 13.22. In the 1,351 turns before or at the first differing move in
each color-swapped pair, with game history and side to move identical,
both averaged 12.02 completed plies. The candidate was deeper 162 times,
shallower 159 times and tied 1,030 times. This subset emphasizes early
play. Root depth alone cannot count the changed reduced scouts.

Both PGN and final autosave agree with the logged result. The 200 opening
pairs, options, executable and frozen file hashes were verified. The
[match directory](/home/nicu/fastchess/matches/lmr-c040-a10-vs-base-60plus1-200pairs-20261123/)
contains the receipt and original PGN. The PGN SHA-256 is
`c2cf91253ed77a75eddf36daa3da51a3dea145c45f754925d15205479b92fee5`.

## Reproduction

From this topic checkout:

```bash
make build/release-avx2/chilo
build/release-avx2/chilo --lmr-depth-coefficient 0.40 --lmr-depth-anchor 8
```

Launch the same binary without the LMR arguments for the control.

## 120k-node cloud candidate

An activation check on `develop` at `e1fd0ae` replayed 96 roots from distinct
opening pairs, with 32 each in early, middle, and late play. Both sides used
g4t4, 24 MiB Hash reset per root, replayed game history, and no tablebases.
At 120k nodes, coefficient 0.40 and anchors 10, 6, and 5 changed at least one
scout depth in 5, 70, and 91 roots respectively. Anchor 5 affected 63 of 64
early and middle roots and changed 4 of 96 root moves. The check measures
activation.

The cloud candidate is [exp-lmr-depth040-anchor5](profiles/exp-lmr-depth040-anchor5.json).
Use the same collector with [search-04-see-checks](profiles/search-04-see-checks.json)
as the control. Both use PV-before and return the last completed root
iteration in cloud selfplay. Each candidate interior move is counted in
`lmr_depth_scaled_scouts` if its scout depth differs from the base on that
visit after rounding, PV adjustment, and clipping. The run contract fixes
120k nodes/move, color-swapped pairs sampled in one random permutation of
all 23,535 unique book positions, and normalized SPRT [0,5] with alpha and
beta 0.05. The maximum is 47,070 games with earlier stopping at either boundary.

## Cloud result on December 9, 2026

The 120k-node comparison of **0.40 / 5** versus scaling off reached the full
**23,535-pair cap (47,070 games)**, with PV-before on both sides. The result
was **inconclusive at the cap**. The final LLR was **+0.5985** within
**±2.9444** for the normalized [0,5] SPRT. The frozen collector was built
from `8d9073f`, and the opening order used seed `814187610`.

| Metric | Candidate versus control |
| --- | ---: |
| Score | 50.3155% |
| Wins / draws / losses | 15,763 / 15,841 / 15,466 |
| Ordinary Elo, 95% margin | +2.19 ± 2.45 |
| Normalized Elo, 95% margin | +2.81 ± 3.14 |
| Pentanomial counts | [2263, 5049, 8722, 5130, 2371] |
| Summed game time | 197 h 38 min 49 s (15.12 s/game) |

Scaling changed at least one scout depth on 2,390,489 of 2,424,281 candidate
moves (98.61%). The control recorded zero scaled scouts. Completed-depth
P10/median/P90 were 7/8/11 on both sides, with means 8.980 for the candidate
and 8.901 for the control. These aggregates describe the positions visited
by each side in the match.

The result bundle matched the sender's SHA-256. The returned settings,
collector/net/book identities, shuffled opening order, terminal record, and
recomputed paired statistics matched the frozen run. The archive is retained
under `build/cloud-packages/results/`. Its full game journal remains on the
cloud host.

[Final result](evidence/lmr-depth040-anchor5-120k-20261209/results.json) ·
[Search diagnostics](evidence/lmr-depth040-anchor5-120k-20261209/diagnostics-summary.json) ·
[Verification receipt](evidence/lmr-depth040-anchor5-120k-20261209/verification.json)

## Adoption

On December 9, 2026, the operator selected coefficient **0.40** and anchor **5**
as the default on `develop`. The decision uses the positive point estimate
of +2.19 Elo and the reported 96.02% likelihood of superiority at 120k nodes.
The frozen SPRT result remains inconclusive at the cap.

[search-08-lmr-depth](profiles/search-08-lmr-depth.json) and
`baseline/search-08-lmr-depth` pin the adopted configuration. It applies
the depth scaling to `search-07-pve`, keeping PV-before and the equal-minor
piece table. The cloud match used the earlier `search-04-see-checks`
framework. The combined profile's timed strength remains unmeasured.

Use `--lmr-depth-coefficient 0` to select the unscaled control in a direct UCI
run. Existing named profiles and fixed-node match configurations with no
depth-scaling field preserve their scaling-off interpretation.
