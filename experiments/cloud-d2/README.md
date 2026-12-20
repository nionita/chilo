# Chilo D2 fixed-depth diagnostic

Linux x86-64 AVX2, Python 3.8+ standard library. Run from this extracted
folder under /home/ubuntu. No network, Stockfish or Python packages needed.
Verify with ./run.sh check. Use one start command at a time.

    nohup ./run.sh pilot >> progress.log 2>&1 </dev/null &
    tail -f progress.log

The first 60 roots cover 10 per phase and sample. The pilot stops.
After checking throughput continue with the following command.

    nohup ./run.sh full --resume >> progress.log 2>&1 </dev/null &

To run straight through from a fresh extraction use ./run.sh full in the
same nohup command without --resume. For interrupted runs append --resume
to the original mode. Watch progress.log and run/pid. To pause, touch
run/STOP and wait for the current search. Remove run/STOP before resuming.
Keep all package files and run/ together. Never unpack over this folder.

Each run/INDEX-LANE.json contains all completed depths in order with
cumulative nodes, UCI move and score. Lane 0 fills missing D1 controls.
Lanes 300 and 450 add D2 to D1 250. All later FP depths are off.
A cap below depth 10 is recorded explicitly. Compare only observed
depths. Original D1 records and all move judgement stay local.

After full completion use ./run.sh collect once. This verifies records
and creates /tmp/chilo-d2-depth-20261220-results.tgz with the manifest,
contract and compact traces. Keep the printed SHA-256 and return that
archive via the shared transfer folder. Keep the originals until verified.
