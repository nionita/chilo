# Four-day futility tests, 23 December 2026

Prepared only. Both series run independently. Use Linux x86-64 AVX2,
Python 3.9+ and sha256sum. No Python packages needed on the server.

## Local

```bash
cd ~/fastchess/matches/chilo-fp-four-20261223 || exit
python3 series.py verify || exit
nohup python3 -u series.py start >>progress.log 2>&1 </dev/null &
tail -f progress.log
```

## Cloud

Copy chilo-fp-four-20261223.tgz and chilo-fp-four-20261223.tgz.sha256
from /PUBLIC/transf to /tmp on the cloud. Both round-tripped identically.
Expected archive SHA256 d0aa9d335d5482fe5e9763a35d70bb4c5baad0eca1c795e1fe3311ec840539a2.
No earlier packages required. Use a fresh directory only for initial setup.

```bash
cd /tmp || exit
n=chilo-fp-four-20261223
sha256sum -c "$n.tgz.sha256" && gzip -t "$n.tgz" || exit
mkdir "/home/ubuntu/$n" || exit
tar -xzf "$n.tgz" --strip-components=1 -C "/home/ubuntu/$n" || exit
cd "/home/ubuntu/$n" || exit
python3 series.py verify || exit
nohup python3 -u series.py start >>progress.log 2>&1 </dev/null &
tail -f progress.log
```

## Both hosts

Ctrl-C leaves the detached series running when following the log.
In the original series directory, touch STOP to drain active pairs.
Wait for Paused. After interruption or pause resume there without
extracting again. Status checks the lock and refuses while still active.

```bash
python3 series.py status || exit
rm -f STOP
nohup python3 -u series.py resume >>progress.log 2>&1 </dev/null &
tail -f progress.log
```

Each checkpoint is one complete color-swapped pair. A hard interruption
can replay an uncommitted pair. Keep work/ for diagnostics. Never modify
the frozen inputs. After Complete on the cloud, run

```bash
cd /home/ubuntu/chilo-fp-four-20261223 && python3 series.py collect
```

Return /tmp/chilo-fp-four-20261223-results.tgz via FTP and send its printed
SHA256. Preserve local pairs in place. The progress lines report each
comparison in candidate-first order with completed pair count, five
pentanomial counts, score fraction and conventional Elo. Inspect abnormal
terminations and depth ceilings before inference.

## Frozen design

Fixed lengths with no early stopping. Each series interleaves three
comparisons on identical openings within a host. Random independent
book samples across hosts, sampled without replacement within a host.
Each game has fresh engines, g4-1450-900-12, one thread per engine,
24 MiB hash, no tablebases or score adjudication. Same source 538d1479
plus frozen piece-values.patch. See manifest.json and SHA256SUMS in
each series for exact build flags, profiles, settings and hashes.

| Engine | D1 | D2 | D3 | D4 | D5 |
|---|---:|---:|---:|---:|---:|
| step3 |250|300|0|off|off|
| step4 |250|300|0|376|off|
| step5 |250|300|0|376|752|
| original |0|51|174|501|752|

Disabled is the infinite-margin limit implemented by maximum FP depth.
Zero means aggressive pruning. D4 376 reuses the earlier one-factor
screen. D5 752 is the transferred original value. D1–3 are sequential
candidates. Neither D4 nor D5 has a fitted optimum in this context.

Cloud 240k nodes/move, one serial worker, 1,350 pairs each, seed
1500324920. 8,100 games × 139.74 plies at about 793k nodes/s gives
95 hours before overhead. Local 40+0.4, four concurrent pairs, 1,920
pairs each, seed 1014871917. Scaling 3,840 games in 8 hours at 10+0.1
by four times the clock and three times the games gives 96 hours.
Actual duration depends on host speed and game lengths. These are
fixed samples with no wall-clock cutoff.

Cloud SHA256SUMS digest eddd8188b0c851e29e9ec3e36d8b23040e7425bf57228afb11cc3c04e3960437.
Local SHA256SUMS digest 8ea0ae767b58555e1cff305acd88465edc13792eabe74cbe89f084ecca6e6b84.
The frozen qualification.json records each engine's cold completed
depth, node trace and actual move on the first 96 deep grid histories.
Pilot mean depth differences and paired standard errors at 240k below.
Freeze an intentionally simple benchmark before looking at outcomes.
Use zero expected signed damage and 6.79/.2016 = 33.68 Elo/ply from
the earlier D3 10+0.1 estimate and 320k depth gain. This mixes budgets,
uses a noisy single calibration and ignores interactions and horizon
effects. It is an extrapolation to test against predicting zero for
both controls, with no established accuracy.

| Comparison | H ± SE | Depth-only Elo |
|---|---:|---:|
| step4 vs step3 | +.0521 ± .0400 | +1.75 |
| step5 vs step4 | +.0104 ± .0180 | +0.35 |
| step5 vs original | −.2396 ± .0638 | −8.07 |

Report each direct contrast separately by control. Compare forecast
errors with the zero predictor. Bootstrap whole opening IDs across
all three arms for joint uncertainty. Do not sum Elo or treat games
from a pair as independent. Historical uncertainty suggests about
±8–10 Elo per comparison. Small effects will remain unresolved.
Extract game histories from pairs/*.pgn only after auditing results.
Group all games from a shared opening before splitting new positions.
Exclude overlapping opening families from independent validation.

## Severe D3 roots

From analysis/ run python -B grid_tail.py with build/fp-deep-grid-20261223
and build/fp-site-b-20261222 as arguments. tail.csv identifies every
root with at least one absolute loss of 25 expected-score pp or more
in 48 cells. Of 9,992 roots, 275 qualify. There are 2,577 severe cells
but only 335 distinct within-root ordered move comparisons. On 191
roots, 229 comparisons have both saved 6M Stockfish labels. Of those,
226 retain direction and 175 retain both direction and severity.
Coverage is selective. No inference to ungraded comparisons or causal
attribution to a particular cut. Severe cases by phase were 117/3334
opening, 107/3333 middlegame and 51/3325 endgame. Only eight roots
were in check. 66 had a capture among severe move alternatives.

Dev has 99 net harmful, 70 net helpful and one tied severe root.
Validation has 53/51/1. Twenty-eight roots show both signs. Removing
the ten roots per split with largest absolute summed severe effect
changes dev B from .110 to .106 and validation from −.075 to −.016.
Repeated decisions give a few helpful validation positions high weight.
For example opening-3227 repeats Nb5 vs Bd4 in all 48 cells (+48 vs
+132 cp at 6M). In endgame-0778 the 6M lines are 41.b7 Kxb7 42.Kb5 h5
(−455 cp) vs 41.d5+ Kxb6 42.dxe6 Kc6 43.e7 (+610 cp). These are
tactical examples of pruning-side improvements at matched depth.
The evidence does not establish a general beneficial pruning mechanism.

## Cloud return, 27 December 2026

Archive ~/Tune/futility/cloud-10k/chilo-fp-four-20261223-results.tgz
SHA256 6d42fd31ed4f697f162f74e8325383cdfb10ea70bf7a4b845e27c6643f7e81a1.
Run report_cloud.py with the original package directory and archive
as arguments. All 4,050 pair checksums, openings, colors and results
agree with the terminal counts. All 8,100 terminations were normal.
20,000 bootstrap draws resample 1,350 opening triples jointly, seed
20261227. Intervals below are pointwise 95%. Depth change is reported
PGN depth on the first ply of each game, paired by identical opening.

| 240k comparison | W/D/L | Conventional Elo [95%] | Forecast | First depth change |
|---|---|---:|---:|---:|
| step4 vs step3 | 774/1140/786 | −1.54 [−10.94,7.72] | +1.75 | +.0393 |
| step5 vs step4 | 831/1128/741 | +11.59 [2.44,20.87] | +.35 | +.0067 |
| step5 vs original | 803/1124/773 | +3.86 [−5.92,13.65] | −8.07 | −.2837 |

All three depth directions matched the pilot. Only the second Elo
direction matched. The D5 contrast barely clears zero after Bonferroni
adjustment across three comparisons (bootstrap interval +.13 to +22.81).
This is a fixed-node signal conditional on D3=0 and D4=376. It does
not establish D5 optimality, timed strength or a cause. The depth-only
forecast missed the observed magnitude. Keep the 40+0.4 test separate.

## Local 40+0.4 closeout, 27 December 2026

Run python -B report_cloud.py ~/fastchess/matches/chilo-fp-four-20261223
with no archive argument. The receipt, 5,760 pair hashes, reversed
colors, FENs, time controls, results and terminal counts agree. All
11,520 games ended normally, no time losses or crash terminations.
Elapsed 96h06m45s. Same paired opening bootstrap as above, now 1,920
openings, 3,840 games per comparison. Depth is the first reported search
per side on matched starting positions, not a game-wide average.

| Comparison | W/D/L | Score | Elo [95%] | Forecast | First depth change [95%] |
|---|---|---:|---:|---:|---:|
| step4 vs step3 | 1065/1794/981 | 51.09% | +7.60 [−.18,15.30] | +1.75 | +.066 [.047,.085] |
| step5 vs step4 | 1011/1852/977 | 50.44% | +3.08 [−4.43,10.59] | +.35 | +.008 [−.005,.021] |
| step5 vs original | 1020/1876/944 | 50.99% | +6.88 [−.81,14.48] | −8.07 | −.267 [−.293,−.242] |

All timed intervals include zero. Step5 reached 10.154 plies against
10.421 for Original. The full-tuple depth-only forecast missed the
direction of the point estimate at both controls. The D5 fixed-node
advantage is still uncertain in timed play. No attribution to individual
cuts, no direct D3=0 vs D3=300 test, and no adoption. Await the separate
persistence experiment for interaction diagnostics.
