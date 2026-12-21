# Paired depth extension, 2026-12-21

One worker, same 10,000 histories, same development and validation split,
g4-1450-900-12, D1=250 D2=300, D3 off/0/174/750, D4+ disabled. Each
lane searches cold to 1,280,000 nodes, retaining all completed iterations
and the actual decision. Total 51.2 billion nodes. The earlier 25.8
billion nodes took 8.96 hours of recorded work. Expect roughly 16–18
hours if throughput holds, with fewer process starts.

Extract beside ~/chilo-fp-10k-20261221. Keep the previous directory.
The new runner copies its verified probe, weights.bin and roots.json.
If necessary restore the previous package and its weights first.

```sh
./run.sh check
nohup ./run.sh full >>progress.log 2>&1 </dev/null &
tail -f progress.log
```

Pause with touch run/STOP. After exit remove that marker and resume with
nohup ./run.sh full --resume >>progress.log 2>&1 </dev/null &.
After completion run ./run.sh collect and return the printed /tmp archive
and SHA256. No Stockfish on the server.

## Analysis plan before seeing local utility labels

Verify all hashes, IDs and lanes, then compare every earlier 320k trace
with the matching prefix. Keep ties and depth limits flagged. Derive
completed choices at 400/500/640/800/1000/1280k. Actual partial choices
are available only at directly searched caps. Reuse matching local move
labels and extend the D2 control as needed. Score new moves locally only.

Primary depth variable is completed control depth. For each adjacent
depth pair reached by the same root compare independently judged D2
utility at d+1 vs d, signed D3 damage at equal depth, and extra depth
H at matched node caps. Estimate the first two curves on common roots
within each depth comparison. Record coverage and repeat on a common
depth range to check selection by position difficulty. Also compare
within-root changes at assigned 320k vs 1280k, including actual decisions
and differential partial effects. Preserve direct results for all roots.
Cluster bootstrap by root within phase. Fit only on development and
keep the original 4,000 validation roots separate. Freeze shallow forecasts
before checking deeper validation errors. The deeper observations are
paired follow-ups, not independent samples. This measures fixed margins.
Any proposed iteration-dependent policy needs a separate search test.
