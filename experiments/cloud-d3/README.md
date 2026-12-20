# Uncapped D3 node searches

Extract into /home/ubuntu/chilo-d3-nodes-20261220. Run ./run.sh check.
It copies roots.json and weights.bin from the previous sibling directory
chilo-d2-depth-20261220 only after SHA-256 verification. If relocated,
copy the two original files here before check. Linux x86-64 AVX2 and
Python 3.8+ standard library. No Stockfish or other packages required.

    nohup ./run.sh full >> progress.log 2>&1 </dev/null &
    tail -f progress.log

One worker, 3,200 roots, four settings, three independent node budgets.
D1 250 and D2 300 always. D3 off, 0, 174 and 750. D4+ off. Cold TT per
search, complete iterations only. Each run/INDEX-LANE-BUDGET.json stores
the full trace, node count and cuts. Depth 64 is a safety guard and
hitting it is an error. See run/pid for the launcher PID.

Touch run/STOP to pause after a search. After exit remove run/STOP
and use nohup ./run.sh full --resume >> progress.log 2>&1 </dev/null &
to continue. The same resume command works after interruption.
Do not start a duplicate. Run ./run.sh collect after completion to
verify and create /tmp/chilo-d3-nodes-20261220-results.tgz with SHA-256.
Return that file and hash through the usual transfer folder.
