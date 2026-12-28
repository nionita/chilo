# D3=300 against D3=0 with D4 and D5 active

Cloud only, fixed 240,000 nodes per move. Compare persistence F against E,
[250,300,300,376,752] vs [250,300,0,376,752]. Both on source 538d1479
with the same historical piece-value patch and g4-1450-900-12 net.
One serial worker, one thread per engine, 24 MiB hash, no tablebases or
score adjudication. Reuse fastchess, net.bin and step5 from the sibling
chilo-fp-four-20261223 directory, verified by digest before copying.
The UCI version strings are identical. Pair names d300 and d0 identify
the two executables. The positive direction favors d300.

Openings sampled without replacement with a recorded fresh seed, excluding
the previous 1,350 cloud openings. Each pair swaps colors. Normalized
pentanomial SPRT [0,5], alpha=beta=.05, after every pair. H0 or H1
terminates the series. At 5,000 pairs without crossing it is inconclusive.
At the previous host rate allow about 100 hours to the cap. This tests
one node budget, not an interaction with time control.

From a fresh extracted directory under /home/ubuntu on Linux AVX2:

    ./run.sh check
    nohup ./run.sh start >>progress.log 2>&1 </dev/null &
    tail -f progress.log

Pause with touch STOP, then wait for Paused. A pair is the checkpoint
unit. Resume in the same directory after any interruption. A held lock
prevents duplicate runners. Leave any uncommitted remnants in work/.

    ./run.sh status
    rm -f STOP
    nohup ./run.sh resume >>progress.log 2>&1 </dev/null &

Status verifies all completed pairs while idle. Resume rebuilds the
sequential test in order and replays only uncommitted pairs. After
Complete run ./run.sh collect and send the printed SHA256 and the
/tmp/chilo-d300-240k-20261228-results.tgz file through FTP.
Keep PGNs in the original directory. For WebDAV use split -b 16M -d
on the result if needed to avoid large-file transfer corruption.

## Reproduction on the preparation host

Use the original g4-1450-900-12/source tree and the Step5 flags from
build/fp-four-20261223/flags5. Build each UCI engine with a separate
BUILD_DIR and EXTRA_CPPFLAGS via the historical release-avx2/chilo
Makefile target. Change only the third active margin from 0 to 300.
The d0 rebuild matched the previous step5 SHA256 exactly. Compile stats.cpp
with match_statistics.cpp using g++ -static -O3 -std=c++17 -I. from
the repository root. Run qualify.py BUILD PRIOR with the d0 and d300
executables in BUILD and chilo-fp-persistence-20261227 as PRIOR. All 16
cold 240k searches on eight histories matched the runtime-margin driver
for selected move, completed move, depth and completed nodes.

Use prepare.py BUILD OLD OUT [SEED] from the committed revision.
OLD is the original chilo-fp-four-20261223 package. Supply absolute paths.
A separate --test package runs four pairs at 500 nodes. The smoke series
paused after pair one, verified it, resumed to the cap and collected all
eight games. Synthetic all-win and all-loss streams reached H1 and H0.
