# D3 budget and root decisions, 21 December 2026

Use one AVX2 Linux worker with Python 3.8+ and the verified weights.bin from
the sibling chilo-d3-nodes-20261220 or chilo-d2-depth-20261220 directory.
The runner copies it automatically. If both are gone, supply the matching
g4-1450-900-12 file as weights.bin. Run from this extracted directory.

```sh
./run.sh check
nohup ./run.sh full >>progress.log 2>&1 </dev/null &
tail -f progress.log
```

Optional pilot replaces full with pilot for the first 60 roots.
Pause using `touch run/STOP`. After exit remove that marker if present
and use `nohup ./run.sh full --resume >>progress.log 2>&1 </dev/null &`
to continue from the last verified root. After full completion use
`./run.sh collect` once and return the printed /tmp archive and digest.

The sample uses archived Chilo self-play histories, one root per opening,
excluding prior study starts and positions and current match book starts.
Phase is assigned by plies from the supplied start and piece count in pool.py.
The 6,000 development roots and 4,000 held-out roots are phase balanced.
Fit on development only. This is a stratified diagnostic population.

D1=250 D2=300, D3 off/0/174/750, D4+ disabled. Each root has twelve cold
searches. Trace row d-1 gives cumulative completed nodes, move and score
at depth d. Use the 320k trace for the completed grid in manifest.json,
checking boundary ties against direct searches where available.
Compare direct 125k and 200k decisions [depth,move,score] with their last
complete iterations. A lower_bound score is provisional. Interrupted
metadata gives depth, finished root moves and discarded move. Keep depth
limit cases separate. Cold node caps omit timed play and warm TT effects.
Judge distinct choices locally later. No Stockfish or games run here.

For local reproduction stage pool.py and compile.sh with probe.cpp under
build/fp-10k-stage-20261221. Retain the original provenance and roots since
source archives can grow. Copy roots.json, probe, README.md and run.* to the
package directory and invoke prepare.py with the committed revision.
