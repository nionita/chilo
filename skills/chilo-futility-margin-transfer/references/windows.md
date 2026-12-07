# Search windows and rate matching

At the forward-futility gate, capture one row per sampled eligible move just
before applying `static_eval + futilityMargins[depth] <= alpha`. Record the
FEN before the candidate move, with `alpha` and static evaluation from that
parent's side to move. The recorded depth is the remaining depth at the gate.
Use finite search windows and legal move histories. A practical diagnostic
samples moves whose original gate gap is within a fixed distance of zero.
Balance trace sources when comparing nets whose searches visit different
positions. Record the sampling rule, trace origin, source revision, search
parameters, and seeds. Keep the parent path, move, original `beta`, and root
history for the deeper reference replay.

The fitter reads plain or gzipped JSON Lines. Each row supplies the following
fields. Extra trace fields are preserved in the input and ignored by the fit.

| Field | Meaning |
|---|---|
| `opening_group` | Stable ID grouping both colors and all roots from the same opening pair |
| `fen` | Complete parent FEN with the candidate move still unplayed |
| `depth` | Positive remaining depth at the gate, starting at 1 |
| `alpha` | Live integer bound in the parent's side-to-move score units |

Assign the same `opening_group` to repeated openings. Preserve the same visit
weights and row multiplicity when scoring each net. A FEN can legitimately
appear in several visits at different bounds, depths, or moves. Each split
needs windows at every requested depth. The runner checks that the two splits
share zero opening groups.

## Reproduce the r70 fit

The permanent local archive at `~/Tune/futility/nnue-margin-transfer-20261207/`
contains `futility/development-windows.jsonl.gz`,
`futility/heldout-windows.jsonl.gz`, `futility/roots.jsonl.gz`, and the matching
`eval_fen`. `root_key` joins a window to its root record. The archives retain
the original windows from g4t1, g4t4, and g4-96-12. Verify them against
`SHA256SUMS` from the archive directory. Use the installed skill's runner or
the equivalent path under `skills/` in the `develop` checkout. Use the frozen
weights from the timed matches.

```bash
archive="$HOME/Tune/futility/nnue-margin-transfer-20261207"
matches="$HOME/fastchess/matches"
python3 "$HOME/.codex/skills/chilo-futility-margin-transfer/scripts/fit_futility_margins.py" \
  --development "$archive/futility/development-windows.jsonl.gz" \
  --heldout "$archive/futility/heldout-windows.jsonl.gz" \
  --eval-fen "$archive/eval_fen" \
  --reference-weights "$matches/g4-96-12-vs-g4t4-per-net-futility-10plus01-1450pairs-20261206/g496.bin" \
  --candidate-weights "$matches/g4-96-12-r70-vs-r60-10plus01-1450pairs-20261207/g4-96-12-r70.bin" \
  --reference-margins 0,40,145,408,619 --check-margins 0,40,152,427,666 \
  --output /tmp/chilo-r70-futility-fit.json
```

The fitter uses the same evaluator binary for both nets and hashes the
inputs. Its default fit is `0,43,152,427,666`. The report shows the reference,
inherited, fitted, and checked cut counts at each depth on both splits. Integer
scores can make exact rate matches impossible. Ties prefer a margin closest to
the inherited value, then the larger margin.

For fresh traces on the frozen December 6 framework, the archive's
`futility/capture-source/` directory retains the probe executable and its
instrumentation. The executable takes the weights path, then reads groups of
four stdin lines. Line one is `max_futility depth nodes collect seed move`
with `-` for unrestricted moves. The other lines hold the start FEN, current
FEN, and history in UCI notation. It emits one tab-separated `site` line per
selected visit, with parent FEN, move, path, ply, remaining depth, alpha,
beta, static eval, and original margin, in that order. On another search
framework, use the equivalent gate and verify that instrumented and ordinary
searches produce the same result at the chosen fixed-node budget.

Use saved decision-level data for the follow-up reference test. Reconstruct
the parent from `start_fen`, root history, and the path from the root to the
parent. Set the tested move as the only root move, turn off forward futility,
and search it at deeper completed depths against the original live `alpha`.
For r70 the two targets were depths 6 and 8 with caps of 240k and 960k nodes.
Both reference nets had to raise `alpha` at both depths to confirm that the
original cutoff missed an improvement.
