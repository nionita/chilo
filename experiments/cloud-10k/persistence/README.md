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
