# Persistence of forward futility cuts, 27 December 2026

Use a fresh /home/ubuntu/chilo-fp-persistence-20261227 on Linux AVX2.
Keep a sibling chilo-fp-deep-grid-20261222, chilo-fp-deep-20261221 or
chilo-fp-10k-20261221. Check copies roots.json and weights.bin only
after matching their frozen digests. Alternatively place these exact
two files in the new directory. No previous results or Python packages
required. Allow 2 GB free for checkpoints and collection.

    ./run.sh check
    nohup ./run.sh full >>progress.log 2>&1 </dev/null &
    tail -f progress.log

One single-thread worker, no Stockfish, no timed or depth-only jobs.
Only the node limit and a safety ceiling of depth 64 stop a search.
Optional pilot runs three real roots, then continue with full --resume.
Pause with touch run/STOP. After the process exits, use the same directory.

    rm -f run/STOP
    nohup ./run.sh full --resume >>progress.log 2>&1 </dev/null &

The exclusive series.lock rejects duplicate runs. Each search commits
the updated compressed root checkpoint by atomic rename. Resume verifies
the manifest, all saved checksums and search order before continuing.
Do not start a new full run over a pilot. After full complete use

    ./run.sh collect
    sha256sum /tmp/chilo-fp-persistence-20261227-results.tgz

Return that archive through FTP with its digest. Collection refuses
incomplete evidence and existing archives. Keep the original run.

## Experiment

Same 10,000 histories and 6,000/4,000 development/validation split as
the Chilo deep grid. Fixed g4-1450-900-12, historical source 538d1479
with campaign piece values, cold 24 MiB hash, game history replay,
partial root results on, tablebases off. Seven policies, direct 320k
and 1.28M searches each. D1=250, D2=300 throughout.

| Policy | D3 | D4 | D5 |
|---|---:|---:|---:|
| A | 0 | off | off |
| B | 300 | off | off |
| C | 0 | 376 | off |
| D | 300 | 376 | off |
| E | 0 | 376 | 752 |
| F | 300 | 376 | 752 |
| G | 450 | 600 | 750 |

Each result stores actual decision, lower bound and interruption flags,
completed trace [nodes,move,score], total nodes, qnodes, ceiling and
raw FP cuts. Each cells row is an integer array in this order.

1. Remaining depth of the cut (1–5).
2. Actual ply of its parent from the root.
3. All raw cuts including the interrupted iteration, checked against engine totals.
4. Raw cuts in completed iterations only.
5. Distinct first cuts at this depth in completed iterations.
6. Of 5, first cut in last completed iteration, censored.
7. Of uncensored, also searched after that cut in its origin iteration.
8. No later completed iteration entered the parent.
9. Parent entered later but never reached this move.
10. Move reached again and only cut, never searched in later iterations.
11. Move searched in some later completed iteration.
12. At least one later recut, including eventual searches.
13. Cut on every later parent entry, at least one entry required.
14. A later search of this move returned above the then-current alpha.

Columns 6 + 8 + 9 + 10 + 11 equal 5. Columns 7 and 12–14 overlap
other counts. Use 10/(10+11) as persistence conditional on a later
move decision, and 13/(9+10+11) for strict persistence per revisited
identity. Always report exposure and censoring. Neither rate establishes
that an actual error was made or corrected.

Identity is the parent's 64-bit position key, halfmove clock, actual
ply and move bits, with a separate first cut for each origin depth.
A move can contribute to multiple depth cohorts. Transpositions with
the same identity are pooled, without distinguishing repetition paths.
A parent entry means positive-depth alpha-beta body before the TT probe,
after draw and stop checks. QS-only visits are excluded. Search means
a move reached ordinary child search and returned, including reduced
search and TT answers. Later observations use strictly later completed
iterations. Same-iteration searches after the first cut are flagged
separately. No future observation is inferred beyond the cap.

Rows of next give origin depth, ply, iteration delay to first later
move decision, signed depth then (negative for recut, positive for
searched), and count. Grouped counts sum to columns 10 + 11. These
are per-root aggregates, not full move histories.

## Analysis on return

Check contract, prefixes, ceilings and the earlier A/B traces. Grade
changed decisions locally with the same Stockfish 16 1M label contract,
extending depth controls where required. Compare paired root utility
A−B, C−D, E−F and G versus E at both budgets. The principal interaction
is (C−D)−(A−B). A negative value would support the hypothesized extra
cost of D3 zero with D4 enabled. Test the change between budgets too.
Resample whole histories within phase and split across policies and caps.
Check exposure by origin depth and ply, and the change in re-examination
at D3 to D4. Persistence is a post-search diagnostic. Different policies
reach different trees and their cut populations need not be comparable.
There is no isolated D5-only factorial arm with D4 disabled.

## Local reproduction

From this source directory use python -B build.py BUILD OUT with absolute
paths and a fresh existing OUT. BUILD is the historical main build tree.
Place verified roots.json and weights.bin in OUT. Run python -B qualify.py OUT
to compare all 14 searches on the first root against a driver linked with
the unmodified historical search object. Compile test_events.cpp without
NDEBUG to test synthetic visits. Run python -B prepare.py OUT PACKAGE
with PACKAGE under BUILD/cloud-packages. Archive only the resulting
package. The generator inserts observation hooks in a separate translation
unit and leaves engine sources untouched.

## Return and measurement, 28 December 2026

Thirteen chunks 00–12 reassembled to 216,483,237 bytes. The local
archive is ~/Tune/futility/cloud-10k/chilo-fp-persistence-20261227-results-verified.tgz,
SHA256 ef79f9c267c423abb894c37de0acb3aa86cb38def374a022d8a3fb62577285ff.
Use only the verified copy. Earlier same-sized transfers failed integrity
checks. All 140,000 direct results passed contract, prefix, counter and
identity checks. A and B deep traces and both caps' actual moves agree
with the prior grid. Two roots hit the depth ceiling in all 14 searches.
Total recorded work was 137,590 seconds (38.2 h).

Run ingest.py OUT ARCHIVE using the main checkout's
build/fp-persistence-20261228 as OUT and the verified archive above.
It streams the archive, verifies previous labels and produces queue and
panel.npz. The original frozen OUT/runner contains grade.py and the eight
modules from the prior grid runner. OUT/contract is a sorted JSON mapping
of relative runner paths to SHA256. Use python -Bu resume.py "$PWD"
from OUT to run or resume that local four-worker run. Stage 1 fills missing
actual decisions, stage 2 extends D2 and grades completed decisions at the
same Stockfish 16 budget (1M nodes per restricted move). From this source
directory run python -B report.py OUT STAGE with 0 for search diagnostics,
1 for actual utility and 2 for the decomposition. Use one BLAS thread.

Persistence below means only recuts given that a later completed iteration
actually reached the move. Rates are ratios of pooled counts on the 9,998
non-ceiling roots. A first cut at the final completed iteration is censored.
One move can contribute at multiple origin depths. The last columns count
distinct D3 recut-only identities and later alpha raises per root at 1.28M.

| Policy | 320k | 1.28M | Recut only/root | Later raises/root |
|---|---:|---:|---:|---:|
| A | 3.14% | 4.75% | 574 | 66.00 |
| B | 3.20% | 4.97% | 361 | 8.84 |
| C | 32.18% | 35.08% | 4,537 | 67.96 |
| D | 51.27% | 52.04% | 4,056 | 8.59 |
| E | 39.85% | 43.35% | 5,628 | 68.48 |
| F | 63.49% | 64.84% | 5,055 | 8.49 |
| G | 61.57% | 63.10% | 4,149 | 5.37 |

At 1.28M adding D4 changes the conditional rate by +30.33 percentage
points [30.05,30.61] at D3=0 and +47.07 [46.73,47.39] at D3=300.
The larger D3 margin selects fewer, harder-to-recover moves. F has a
higher conditional rate than E yet fewer persistent identities. Roughly
half of first D3 cuts are censored. For E, only 56.4% of uncensored moves
were reached again. Raw D4 and D5 cut counts for E averaged 16,845 and
4,520 per root at 1.28M. These counts include interrupted work.
Later alpha raises are observed only for searched moves and use the new
window. Neither their count nor the recut rate measures missed best moves.

### Paired results

The 295 additional actual-move grades complete both caps for all 10,000
roots. Each interval is pointwise 95%, 4,000 paired whole-history
bootstrap draws within phase and split (seed 20261228). Positive values
favor the first setting. Units are Stockfish expected-score percentage
points, not Elo.

| Actual decision comparison | 320k | 1.28M |
|---|---:|---:|
| A−B | +.0025 [−.0855,.0916] | +.0715 [−.0057,.1498] |
| C−D | +.0068 [−.0829,.0948] | −.0079 [−.0882,.0764] |
| E−F | +.0231 [−.0661,.1124] | −.0132 [−.0918,.0697] |
| G−E | −.0543 [−.1438,.0338] | −.0218 [−.1080,.0609] |
| (C−D)−(A−B) | +.0042 [−.0665,.0757] | −.0794 [−.1675,.0120] |

The primary interaction shifted −.0837 [−.1968,.0284] between budgets.
At 1.28M development and validation estimates were −.0451 and −.1309.
Of 10,000 roots, 1,005 had nonzero interactions and 108 had magnitude
at least 25 pp. Excluding the ten largest absolute interactions gives
−.0604 pp as a sensitivity check. The depth interaction was positive
at 1.28M, +.0214 [.0065,.0365] completed plies. Strong mechanical
persistence therefore coexists with extra depth. The actual utility
interaction is suggestive but inconclusive.

The initial extension helper expected a top-level ID in its diagnostic
checks. The first attempt stopped on a KeyError after stage 1. The
resume.py adapter (SHA256 f535b5e6fc37b60665eb5609bdac5967a397b4b8f747080af8d4ad8f1faa65f6)
passes the verified nested root ID to pipeline.extend. The request,
checks, trace prefix, judge settings and original checkpoints are unchanged.

### Matched-depth attribution

Stage 2 required 1,082 D2 extensions and 37 additional Stockfish labels.
Ten short controls and two ceiling roots leave 9,988 common histories.
For each policy evaluate the D2-only move at its achieved completed
depth. For any paired contrast, G is the difference of those D2 values,
D is G minus the difference N of completed-move values and I is actual
minus completed gain. The same D2 baseline cancels. The decomposition
is exact on the common sample and conditional on that reference path.

| Component of (C−D)−(A−B) | 320k pp | 1.28M pp [95%] |
|---|---:|---:|
| G | −.04349 | +.00798 [−.05067,.06457] |
| D (subtracted) | −.00798 | +.07514 [−.02109,.17007] |
| N | −.03551 | −.06716 [−.15768,.02485] |
| I | +.03975 | −.01236 [−.05463,.02818] |
| Actual | +.00424 | −.07953 |

Most of the deep point estimate comes from matched-depth damage.
All individual component intervals include zero. The data support
repeated pruning as a measurable phenomenon. They cannot establish
that any particular repeated cut was harmful. E−F is the direct test
of changing only D3 in the five-level profile. Its deep estimate is
close to zero. Retain the current experimental settings pending games.
