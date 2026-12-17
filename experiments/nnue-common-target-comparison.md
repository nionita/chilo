# NNUE comparison on common targets

Recorded on 2026-12-07. The two starting exports are `g4t4` and
`g4-96-12` from the December 6 fastchess matches. Both trained with a game
result weight of 0.60. The `g4-96-12-r70` follow-up repeats the 12-epoch
g4-96-12 recipe with weight 0.70 and the same seed. The two training manifests
record identical data paths, sample counts, scales, and other training
parameters. For r70, the best and last checkpoints contain identical weights
from epoch 12. The training loss was 0.163780 and validation loss was 0.164616
under the 0.70 target. The runtime export matched the quantization-aware
reference exactly across 2,048 local validation rows.

## Method

Evaluate the exact same FENs with each exported `.bin` through the same
`eval_fen` executable. Use the evaluated side to move throughout. Convert
each raw engine score with `tanh(score / 600)`. Report root mean squared
error (RMSE) against each target separately on the `[-1, +1]` scale. Lower
RMSE means closer agreement with that target.

- **G4 teacher and result labels.** Use the first 4,096 labelled rows from
  each of `chilo-alpha-7.csv` and `chilo-alpha-5.csv` in the local
  `~/Tune/extract/2026/chilo-g4.tar.zst` archive, in archive order. The main
  teacher target is `tanh(teacher_score / 900)`. Also calculate it at scale
  600 to check sensitivity. Game results are `-1`, `0`, or `+1` from the
  evaluated side to move. The near-equal subset uses the same fixed filter
  for every net, `abs(teacher_score) <= 300`. The training and validation
  memberships of these 8,192 rows are unverified.
- **Later game results.** Use the finished pve versus pv0 match in
  `~/fastchess/matches/pve-vs-pv0-10plus01-1450pairs-20261204/games.pgn`.
  Sample one eligible position per game uniformly from plies 25 through 64
  after the opening-book start, using `random.Random(20261207)` in PGN order.
  There were eligible positions in 2,871 of the 2,900 games. Both players
  used g4t4, so these labels reflect outcomes under those players. For the
  uncertainty interval, resample whole color-swapped opening pairs and
  recalculate the difference in RMSE over 20,000 draws.

These errors use shared targets across exports. Each training run's logged
loss uses its own target blend and can track progress within that run.

## Results

| Sample | Positions | Target | g4t4 RMSE | g4-96-12 RMSE | g4-96-12-r70 RMSE | g4-126-12 RMSE | g4-156-12 RMSE | g4-186-12 RMSE | g4-d14-12 RMSE |
|---|---:|---|---:|---:|---:|---:| ---: | ---: | ---: |
| G4, all | 8,192 | Teacher, scale 900 | 0.191291 | 0.157007 | 0.186907 | 0.136524 | 0.124224 | 0.114718 | 0.240254 |
| G4, all | 8,192 | Teacher, scale 600 | 0.109018 | 0.088464 | 0.113370 | 0.086626 | 0.089662 | 0.098361 | 0.162175 |
| G4, all | 8,192 | Game result | 0.611592 | 0.614948 | 0.613001 | 0.617643 | 0.619652 | 0.626340 | 0.609290 |
| G4, near equal | 5,036 | Teacher, scale 900 | 0.154561 | 0.136611 | 0.164357 | 0.127703 | 0.121536 | 0.115911 | 0.208713 |
| G4, near equal | 5,036 | Teacher, scale 600 | 0.109879 | 0.099962 | 0.124851 | 0.098721 | 0.097240 | 0.098261 | 0.166798 |
| G4, near equal | 5,036 | Game result | 0.750628 | 0.749205 | 0.749056 | 0.748030 | 0.746188 | 0.749351 | 0.748602 |
| Later games | 2,871 | Game result | 0.689695 | 0.684367 | 0.685393 | 0.681350 | 0.680593 | 0.680394 | 0.683581 |

At teacher scale 900, g4-96-12's RMSE was 18% lower on the G4 sample as a
whole and 12% lower near equality. The direction also held at scale 600.
Outcome RMSE was slightly higher on the full G4 sample and lower on the
later games. On the later games the RMSE difference, g4-96-12 minus g4t4,
was -0.00533, with a paired 95% bootstrap interval of [-0.00799, -0.00261].

Relative to g4-96-12, r70 had higher teacher error at both scales, including
near equality. At scale 900 the error rose 19% overall and 20% near equality.
Outcome error was slightly lower on the G4 sample. On the later games it
rose by 0.00103, with a paired 95% bootstrap interval of [-0.00158, +0.00369].
These samples show weaker teacher agreement with the 0.70 weight and an
uncertain effect on outcome prediction.

### g4-126-12 teacher-scale follow-up

The December 9 `g4-126-12` run changed the teacher scale from 900 to 1200.
The manifests record the same dataset path and counts, seed, 600 prediction
scale, 0.60 result weight, and 12-epoch cosine schedule. Both checkpoints
contain the same epoch-12 weights. Its training loss was 0.120529 and its
validation loss was 0.121121 under the 1200 target. Export parity was exact
on 2,048 local rows against the quantization-aware reference.

Against the fixed scale-900 teacher target, g4-126-12's RMSE fell 13.0%
overall and 6.5% near equality relative to g4-96-12. Its game-result RMSE
rose slightly on the full G4 sample and improved on the later games. On the
later games the difference was −0.00302, with a paired 95% bootstrap
interval of −0.00530 to −0.00068. Both players in that sample used g4t4.

The [score-range check](evidence/nnue-common-target-20261207/queen-score-comparison.json)
used the same 20,000 saved positions. The learned output bounds narrowed
from −1364/+1367 to −1255/+1254. Exact bound hits fell from 145 to 75 across
all positions and from 128 to 66 on the 1,064 positions with unequal queens.
On the 128 unequal-queen positions that reached a g4-96-12 bound,
g4-126-12 emitted 40 distinct scores, with 66 positions still at an output
bound. The number of distinct scores on all 20,000 positions fell from 1,881
to 1,742.

On the existing 96-position queen-imbalance reference set, g4-126-12 broke
more ties and disagreed more often with the deeper search's mate-category
ordering. Its comparisons were 366 agreements, 167 reversals, and 43 ties
against 338, 83, and 155 for g4-96-12. This is a targeted sample selected
at the older g4t4 bounds. It gives mixed evidence about the accuracy of the
extra distinctions.

#### g4-126-12 search calibration

| Net | Shared piece values P / N / B / R / Q | Futility margins at depths 1–5 |
|---|---|---|
| g4-96-12 | 167 / 597 / 597 / 789 / 1286 | 0 / 40 / 145 / 408 / 619 |
| g4-126-12 | 157 / 529 / 529 / 707 / 1128 | 0 / 40 / 135 / 370 / 548 |

The piece values use the same 20,000 roots, 133,800 single removals, and
96,297 balanced trades. g4-126-12's raw near-equal single-removal medians
were 157 / 511 / 547 / 707 / 1128. The proposed table uses their minor-piece
midpoint of 529 on both sides and passes the ordering category bounds. The
queen value follows the same provisional removal estimate as g4-96-12.
On the shared near-equal sample, 38.4% of queen removals came within 100
points of g4-126-12's bounds. The queen-for-two-rooks trade had a median
effect of +15 native units.

Matching g4-96-12's cut counts on 55,153 development windows gave
`0 / 36 / 135 / 370 / 548`. The g4t1 anchor agreed within one point at
depths 3–5. On 18,432 held-out windows, the fitted depth-5 margin restored
73 cuts out of 148, matching g4-96-12. The inherited margin gave 45 cuts.

Keep depth 2 at 40. Among 42 newly pruned decisions checked with both
nets at depths 6 and 8, the one confirmed miss came from lowering depth 2
to 36. In `8/1R2ppbk/7p/4P3/3p1P1P/8/2q5/5RK1 b - - 1 38`, Black's `Qc3`
raised the original alpha of 690 in all four reference searches. At depths
3–5, 29 moves stayed at or below alpha in both references and one check
was incomplete. Across 128 fixed-node searches at 200,000 nodes, the
proposed table increased depth-4 and depth-5 cuts by 13.4% relative to
using the inherited g4-96-12 margins on g4-126-12. Mean completed depth
moved from 8.125 to 8.133, with three best-move changes.

The [calibration record](evidence/nnue-common-target-20261207/g4-126-12-calibration.json)
contains the measurements and checks. The raw rows and reference results
are archived under `~/Tune/futility/nnue-margin-transfer-20261207/g4-126-12/calibration/`.

### g4-126-18 training continuation

The December 13 run loaded the epoch-12 `g4-126-12` weights and trained six
more epochs on the same G4 dataset, with target and prediction scales
1200/600 and result weight 0.60. It started with fresh AdamW state. The new
cosine schedule raised the learning rate from the previous ending value of
`0.0001` to `0.003`, then tapered back to `0.0001`.

| Epoch | Learning rate | Training loss | Validation loss |
|---|---:|---:|---:|
| 12 (original) | 0.0001 | 0.120529 | 0.121121 |
| 13 | 0.003 | 0.120305 | 0.121737 |
| 18 (best of the continuation) | 0.0001 | 0.120473 | 0.121130 |

Validation loss fell every epoch after the initial jump. Epoch 18 finished
`0.0000087` above the original checkpoint. The run measured the combined
effect of the learning-rate jump and the fresh optimizer. To test whether
more epochs help on the same data and objective,
start with a control at the original ending rate and compare against the
original checkpoint on the same validation split. A higher restart rate is
a separate experiment. Epoch 12 remains the baseline.

## Playing-strength context

Each side used piece values measured from its own net. The two per-net
margin matches used identical binaries, weights, margins, and source book,
with independent opening seeds.

| Time control | Futility margins | Games | g4-96-12 score | g4-96-12 Elo |
|---|---|---:|---:|---:|
| 10+0.1 | Shared | 1,100 | 53.32% | +23.09 ± 16.29 |
| 10+0.1 | Per net | 2,900 | 51.53% | +10.67 ± 9.56 |
| 60+1 | Per net | 390 | 56.41% | +44.79 ± 25.10 |

The 60+1 match finished 135 wins, 170 draws, and 85 losses for g4-96-12.
Its lead was 34.12 Elo larger than at 10+0.1 with the same binaries. A
30,000-draw bootstrap over opening pairs, grouping the 10 shared opening
positions across controls, gave a 95% interval of +7.41 to +60.95 Elo for
the difference. The long-control match is archived in
`~/fastchess/matches/g4-96-12-vs-g4t4-per-net-futility-60plus1-195pairs-20261207/`.

The static errors and match results measure different properties, and the
two training recipes differed beyond their teacher scales.

### g4-126-12 versus g4-96-12 at 10+0.1

The December 9 match used each net's calibrated piece values and futility
margins on the same search framework. With fresh opening seed `1183738043`,
all 1,450 color-swapped pairs completed normally in 12h 17m 53s. The
g4-126-12 net scored 50.84% over 2,900 games, with 932 wins, 1,085 draws,
and 883 losses. Fastchess reported +5.87 ± 9.94 Elo and 87.66% likelihood
of superiority. The paired outcomes were `[135, 323, 493, 356, 143]`.

The 95% Elo interval spans −4.07 to +15.81. The point estimate favors
g4-126-12, and the playing-strength result at this time control remains
inconclusive. The [match log](/home/nicu/fastchess/matches/g4-126-12-vs-g4-96-12-10plus01-1450pairs-20261209/launcher.log)
sits beside the receipt, autosave, PGN, and frozen binaries.

### Barbarossa benchmark at 60+1

On 2026-12-08, the same g4-96-12 build scored 41.25% against the frozen
Barbarossa 0.9.0-r90e binary. All 40 color-swapped pairs completed normally
in 2h 50m 51s. Chilo scored 20 wins, 26 draws, and 34 losses, or
−61.43 ± 66.04 Elo. Both engines used 24 MiB hash, one thread per engine,
and two games in parallel. Tablebases and score adjudication were disabled.
The [match log](/home/nicu/fastchess/matches/g4-96-12-vs-barbarossa-r90e-60plus1-40pairs-20261208/launcher.log)
and its accompanying receipt pin the binaries and opening seed `1256787697`.

Against the same Barbarossa binary, the November 22 `5bc25d0` Chilo run
scored 37.38% over 400 games at 60+1 with 64 MiB hash and Chilo-only Syzygy.
The Elo point estimate improved by 28.23. A 30,000-draw opening-pair
bootstrap grouped the one shared opening and gave a 95% interval of
−44.5 to +99.1 Elo for the difference. The November 30 s35nd/Adjusted run
with 24 MiB hash and tablebases disabled scored 30.00% over 60 games.
These are comparisons of complete engine configurations across different
opening samples.

## Proposed 0.70 versus 0.60 match

| Net | Shared piece values P / N / B / R / Q | Futility margins at depths 1–5 |
|---|---|---|
| g4-96-12 | 167 / 597 / 597 / 789 / 1286 | 0 / 40 / 145 / 408 / 619 |
| g4-96-12-r70 | 184 / 649 / 649 / 901 / 1359 | 0 / 40 / 152 / 427 / 666 |

The r70 piece-value run reused the original 20,000 development positions,
evaluator, and perturbation seed. All 133,800 single removals and 96,297
balanced trades matched the 0.60 run by position and removed squares. The
r70 single-removal medians near equality were 184 / 625 / 673 / 901 / 1359.
Use the midpoint for knight and bishop to keep clean minor-piece exchanges
at zero in SEE. The proposed table passes the ordering category bounds.
The queen estimate follows the same removal convention as the 0.60 table
and is provisional. About 94% of r70 queen removals in the common near-equal
sample reached within 100 points of its output bound. The balanced
queen-for-two-rooks trade had a median effect of +25 r70 units.

Fit the futility margins to the 0.60 build's cut rates on 55,153 shared
near-cutoff windows from 384 roots. The original g4t1 margins gave a
secondary target. They agreed within two points at depths 3–5. The full
0.60 fit yielded 0 / 43 / 152 / 427 / 666. At depth 2, the inherited
margin of 40 matched the control rate more closely on the 128 held-out
roots, so keep 40 for the match.

At 200,000 nodes per held-out root, the proposed table reduced r70's
depth-4 and depth-5 cuts by 5.6% relative to inheriting the 0.60 table,
with the same best move on all 128 roots. Mean completed depth was 8.20
versus 8.21. The full fit changed 11 moves and averaged 8.16. Deeper
reference searches graded 46 affected cuts from the full fit. Both nets
agreed that 42 moves stayed at or below alpha, and four checks were
inconclusive. These checks support a starting table for a timed test.

Use the same framework and the previous 0.60 binary. Use each net's
shared piece values for SEE, move ordering, promotion gains, and the
check-extension gate. Keep the existing g4t4 delta capture gains and
the +500 delta margin on both sides. The proposed screen is 10+0.1,
two concurrent single-thread games, 24 MiB hash, a 50 ms time margin,
tablebases and score adjudication disabled, and 1,450 randomized
color-swapped pairs. At the previous pace that is about 12.5 hours.

The [match proposal](evidence/nnue-common-target-20261207/match-proposal.json)
records the conditions and hashes. The committed evidence also includes the
[piece measurement](evidence/nnue-common-target-20261207/piece-values-vs-r60.json),
[calibration](evidence/nnue-common-target-20261207/futility-calibration.json), and
[held-out replay](evidence/nnue-common-target-20261207/futility-replay.json).
The [futility-margin transfer skill](../skills/chilo-futility-margin-transfer/SKILL.md)
documents the general procedure. Its fitter reproduced the
[original r70 cut counts](evidence/nnue-common-target-20261207/r70-fit-verification.json)
from the archived windows.

The timed match finished on 2026-12-08 after 12h 22m 27s with opening seed
`1926458747`. All 1,450 pairs completed normally. At 10+0.1, r70 scored
50.43% with 892 wins, 1,141 draws, and 867 losses. Fastchess reported
+3.00 ± 9.82 Elo, or a 95% interval of -6.82 to +12.82 Elo.
The paired outcomes were `[122, 357, 483, 350, 138]`.

r70 had a small positive point estimate. The interval includes both a small
loss and a gain at this time control, so the playing-strength result is
inconclusive.

The receipt, PGN, and final match log are in
`~/fastchess/matches/g4-96-12-r70-vs-r60-10plus01-1450pairs-20261207/`.

## December 14–16 teacher-scale and architecture follow-ups

The 1,500 and 1,800 teacher-scale runs used a 64×8 network, prediction
scale 600, and result weight 0.60, with the same seed and 12-epoch cosine
schedule as the 1,200 run. The proposed 64×16 test did not take place in
the 1,500 run. The manifest confirms hidden layer 2 was 8. The later
g4-d14-12 run used 64×16 at 1200/600 and also raised result weight to 0.95,
so its result combines two changes.

| Net | Epoch-12 training loss | Epoch-12 validation loss | Shared P / N / B / R / Q | Futility margins, depths 1–5 |
|---|---:|---:|---|---|
| g4-156-12 | 0.120427 | 0.120986 | 148 / 480 / 480 / 609 / 964 | 0 / 40 / 133 / 346 / 500 |
| g4-186-12 | 0.120443 | 0.120987 | 141 / 449 / 449 / 558 / 874 | 0 / 40 / 133 / 330 / 500 |
| g4-d14-12 | 0.300779 | 0.302084 | 209 / 807 / 807 / 1135 / 1419 | 0 / 53 / 175 / 499 / 841 |

Training losses use each run's own targets. In the fixed-target table,
teacher agreement at scale 900 improved with the 1,500 and 1,800 runs,
while agreement at scale 600 on the full sample worsened. Outcome RMSE
improved slightly on the later games and worsened on the full G4 sample.
g4-d14-12 improved outcome RMSE on the full G4 sample and had substantially
higher teacher RMSE. The timed results below show why these metrics are
diagnostics and playing strength requires games.

On the same 20,000 saved positions, the score bounds for the 1200, 1500,
and 1800 teacher-scale runs were respectively −1255/+1254, −1141/+1145,
and −1059/+1163. The counts at either exact bound were 75, 57, and 21.
On the 128 unequal-queen positions that reached the g4-96-12 bounds,
the three nets emitted 40, 49, and 78 distinct scores. Higher teacher
scales compressed the observed range and reduced exact saturation on
this sample. Piece estimates also fell, with unequal changes by piece,
so the change cannot be represented by one common multiplier.

### Deeper-reference check

A 24-root pilot preceded 240 held-out roots, balanced across three game
phases and excluding pilot opening groups. Chilo depth 2 plus quiescence
picked moves. Stockfish graded the forced moves at 200k and 1M nodes.
Mean regret is the loss in Stockfish score at 1M relative to the best
tested forced move on that root. Mate-scored roots are excluded from the
cp mean. A clear pair required the same winner by at least 25 cp at both
budgets. There were 224 clear comparisons out of 584, and 238 roots
contributed cp regret.

g4-156-12 averaged 44.76 cp regret versus 42.86 for g4-126-12.
The paired difference was +1.90 cp with a 95% interval of
[−5.75, +9.53]. They chose the same move on 144 of 240 roots. Clear
disagreements split 16 versus 17. Swapping the two piece tables changed
node counts and left all picks and pair ordering unchanged on this
sample. Use the per-net tables in timed games, where deeper search can
expose effects this shallow replay misses.

The retained diagnostics are in
`build/nnue-deeper-reference-240-20261214/` and
`build/nnue-piece-table-factorial-20261214/`. The manifests, fixed-target
CSV files, range checks, and calibration data are under
`build/g4-156-12/`, `build/g4-186-12/`, and `build/g4-d14-12/`.

### Comparable timed matches and teacher-scale estimate

The control was the frozen g4-96-12 build. Every candidate used its own
measured shared piece table and estimated futility margins. The matches
used 10+0.1, 24 MiB hash, 1,450 color-swapped opening pairs, and two
concurrent single-thread games. They reused the full opening book and
seed `1183738043` for paired comparisons.

| Candidate | Teacher / prediction scale | Score | Elo and 95% error | Match log |
|---|---|---:|---:|---|
| g4-96-12 | 900 / 600 | 50% by definition | 0 reference | |
| g4-126-12 | 1200 / 600 | 50.84% | +5.87 ± 9.94 | [log](/home/nicu/fastchess/matches/g4-126-12-vs-g4-96-12-10plus01-1450pairs-20261209/launcher.log) |
| g4-156-12 | 1500 / 600 | 51.74% | +12.11 ± 9.71 | [log](/home/nicu/fastchess/matches/g4-156-12-vs-g4-96-12-10plus01-1450pairs-20261214/launcher.log) |
| g4-186-12 | 1800 / 600 | 50.02% | +0.12 ± 9.96 | [log](/home/nicu/fastchess/matches/g4-186-12-vs-g4-96-12-10plus01-1450pairs-20261215/launcher.log) |
| g4-d14-12 | 1200 / 600 | 48.67% | −9.23 ± 9.88 | [log](/home/nicu/fastchess/matches/g4-d14-12-vs-g4-96-12-10plus01-1450pairs-20261214/launcher.log) |

g4-156-12 has the highest point estimate. The common-opening bootstrap
for g4-186-12 minus g4-156-12 gave −11.99 Elo with a 95% interval of
[−25.78, +1.80]. A quadratic through 1200, 1500, and 1800 puts the
peak near 1453. A least-squares quadratic including the 900 reference
puts it near 1372. These are exploratory fits to sparse, noisy results.
Use 1450 as the next teacher scale. Exclude g4-d14-12 from the fit
because it changed architecture and result weight.

### Next training run

Train `g4-1450-900-12` from scratch with 64×8, result weight 0.60, and
prediction scale 900. Teacher scale controls the softening of teacher
labels. Prediction scale sets how raw scores map through the prediction
tanh in the loss. For a fixed blended target of 0.95, its ideal raw
prediction is about 1,099 at scale 600 and 1,649 at scale 900. The actual
range and useful distinctions depend on the trained and exported network.
Check bounds, ties and ordering on queen-imbalance positions, common-target
errors, and timed strength with per-net piece values and futility margins.
Use the fixed 600-unit reporting transform for historical comparability
and label any additional 900-unit loss-space diagnostics separately.

This run changes both scales relative to g4-156-12 (1500/600). A 1450/600
run with the same recipe would isolate the prediction-scale effect.

Single-line Windows Miniconda CMD command from the checkout with the
split-scale trainer. Paths follow the latest training manifests.

```cmd
python scripts\train_nnue.py --dataset "C:\data\extract\2026\chilo\dataset-g4\manifest.json" --output-dir "C:\data\extract\2026\chilo\g4-1450-900-12" --epochs 12 --batch-size 4096 --learning-rate 0.03 --lr-schedule cosine --min-learning-rate 0.0001 --weight-decay 0 --target-score-scale 1450 --prediction-score-scale 900 --result-weight 0.60 --seed 1590230214 --device cuda --init random --quantization-mode fake-byte-shift --input-scale 32 --hidden-scale 8 --output-scale 8 --hidden-size 64 --hidden2-size 8 --num-workers 5 --shuffle-buffer-size 262144 --tensorboard-dir "C:\data\extract\2026\chilo\g4-1450-900-12\tb" --no-tb-hist
```

### g4-1450-900-12 versus g4-156-12

The fixed match finished on 2026-12-17 with 1,450 color-swapped pairs
at 10+0.1. The 1450/900 configuration scored **51.02%** and **+7.07 ± 9.90 Elo**
against the 1500/600 configuration. From the candidate's perspective the
record was 921 wins, 1,117 draws and 862 losses. Fastchess reported 91.93%
LOS and pentanomial counts [134, 316, 498, 361, 141]. The PGN contained all
2,900 completed games and the match lock was free. The result is promising
and remains compatible with a small strength loss or a useful gain.

The comparison used each net's own calibration. The candidate used
piece values [222, 742, 742, 939, 1433] and futility margins
[0, 51, 174, 501, 752]. The control used [148, 480, 480, 609, 964] and
[0, 40, 133, 346, 500]. The two training scales and the search calibration
changed together. This result measures the complete configurations at
this time control.

[Match log](/home/nicu/fastchess/matches/g4-1450-900-12-vs-g4-156-12-10plus01-1450pairs-20261217/launcher.log)
and [frozen receipt](/home/nicu/fastchess/matches/g4-1450-900-12-vs-g4-156-12-10plus01-1450pairs-20261217/receipt.json).

## Add the next export

The [comparison CSV](evidence/nnue-common-target-20261207/comparison.csv) and
[summary](evidence/nnue-common-target-20261207/summary.json) record metrics and
hashes. The r60 and g4t4 weights are frozen in
`~/fastchess/matches/g4-96-12-vs-g4t4-per-net-futility-10plus01-1450pairs-20261206/`.

The local archive at `~/Tune/futility/nnue-margin-transfer-20261207/` contains
the frozen common-target positions, search windows, root histories, and the
matching evaluator. Verify the archive with `sha256sum --check SHA256SUMS`
from that directory. The r70 training manifest and transfer receipt are in
`r70-training/`. The receipt records the received hashes. A separate source
digest was unavailable on FTP. The runtime r70 export is frozen beside the
PGN in the r70 versus r60 match directory above.

The g4-126-12 export, manifest, and score-range evidence are in the
archive's `g4-126-12/` directory, with its own `SHA256SUMS`. The FTP server
provided file sizes. The transfer receipt records local hashes and the
availability of source digests.

Reproduce the four-net table from the Chilo checkout with the same saved rows.

```bash
archive="$HOME/Tune/futility/nnue-margin-transfer-20261207"
r70="$HOME/fastchess/matches/g4-96-12-r70-vs-r60-10plus01-1450pairs-20261207/g4-96-12-r70.bin"
OPENBLAS_NUM_THREADS=1 nice -n 15 .venv/bin/python "$archive/common-targets/compare.py" \
  --add-net "g4-96-12-r70=$r70" \
  --add-net "g4-126-12=$archive/g4-126-12/g4-126-12.bin"
```

Pass another `--add-net NAME=FILE` to append its column to `comparison.csv`.
The runner writes comparison outputs beside the script. Preserve the two
input CSVs so subsequent exports are scored against identical rows and labels.

| Frozen input | SHA-256 |
|---|---|
| `g4-smoke-labels.csv` | `5c7b67bfaba1b3e31de30e18b9bedc3de85860a5feb2b9a3f357c3dc0750bfc6` |
| `later-game-outcomes.csv` | `8541827930bd968b6648ac51614d4f20ad2aa5ed24d46dd031fba0934b116eb7` |
