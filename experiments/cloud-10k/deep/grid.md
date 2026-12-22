# Five additional D3 margins at 1.28M nodes, 22 December 2026

Complete the same nine-setting comparison available at 320k. Hold D1=250
and D2=300, D4+ disabled. Run only D3 50, 100, 300, 450 and 600. Use the
previous deep results for off, zero, 174 and 750. The 10,000 histories,
split, net, executable and 24 MiB hash remain fixed. One worker, 50,000
cold searches, up to 64 billion nodes. The earlier 40,000 searches took
59,617 seconds of measured work, suggesting 20.7 hours plus overhead.

Keep either chilo-fp-deep-20261221 or chilo-fp-10k-20261221 beside the
new directory. Check copies verified probe, weights.bin and roots.json.
Linux AVX2, Python 3 standard library. In the new directory run:

```sh
./run.sh check
nohup ./run.sh full >>progress.log 2>&1 </dev/null &
tail -f progress.log
```

Pause with touch run/STOP. After the worker exits, remove STOP if present
and run nohup ./run.sh full --resume >>progress.log 2>&1 </dev/null &.
Keep the same directory. Check the log for full complete. Run
./run.sh collect and return /tmp/chilo-fp-deep-grid-20261222-results.tgz
and the printed SHA256. Collection verifies completeness and refuses
to overwrite an existing archive. Stockfish grading stays local.

## Paired follow-up analysis

On return verify every completed prefix against fp-margin-grid-20261221
and join by root ID with the verified 1.28M lanes. Flag depth ceilings
and cap ties. Use actual decisions at 320k and 1.28M only. Reconstruct
completed choices at the six deep caps in the manifest. Reuse 1M labels
including local deep completion, extending controls only as needed.

Test whether the 320k inverse H and stretched exponential P shapes transfer
when only their amplitudes are recalibrated from deep D3 zero. Compare
with refitting scales on development data, scoring the five additional
margins on validation. Keep predicted H and P distinct from move utility.
Report paired actual differences against disabled and zero, with the
50 minus zero change from 320k to 1.28M as the primary margin contrast.
Resample whole roots within phase and split. These are exploratory
follow-ups on the same roots. A variable-margin policy needs its own test.
