# Running the screen and tracing a miss

Use the Chilo project virtual environment with `python-chess`, or an equivalent
environment with that module. Use local frozen engines. The reference runner
expects Stockfish-compatible `Threads`, `Hash` and `go nodes` UCI behavior.

## Annotated PGN and frozen replay

```bash
skill=~/.codex/skills/chilo-gameplay-investigation
py=/home/nicu/Sources/chilo/.venv/bin/python
"$py" "$skill/scripts/analyze_gameplay.py" \
  --pgn "$match_pgn" --chilo-name "$name_in_pgn" \
  --chilo "$frozen_chilo" --reference "$stockfish" \
  --output "$analysis_dir" --cases 3 --controls 0 --workers 2 \
  --screen-nodes 150000 --confirm-nodes 1000000 --scales 1 3
```

Add one `--chilo-arg=...` per startup argument. For a separate net use
`--chilo-arg=--weights --chilo-arg=/absolute/net.bin`. For a tablebase match
add `--tables "$syzygy"` and the recorded `--syzygy-limit`. Set
`--hash-mib` to the match value. The receipt hashes inputs and verifies
the contract before resuming. `--stage reference` stops after grading.
`--primary-only` uses the narrower Chilo score-drop screen. Inspect
`references.json` for the candidates, then `replays.json` for cold and
two-search warmed visits. Increase the warm prefix selectively when two
prior searches are insufficient. Changing the Hash size away and back clears
the TT and search heuristics in the Chilo UCI builds used here.

For depth-limited games replay at their actual depth when reproducing a move.
A larger node cap may still finish at the same iteration. Record a completed
depth ladder separately from a node ladder. Match depth, score, completed
nodes and PV between frozen and instrumented runs under the same settings.
Timed replays preserve the game history, with the PGN supplying only an
approximation of the original cache state.

## Focused and full-tree traces

The focused helper uses the instrumented emitter in `search_reply_trace.h`
and the corresponding search hooks. The hooks and reference implementation
are available from `evidence/barbarossa-tactical-replay-20261125`. For the
latest timed-series framework, use commit `916a8b7` and the `trace.patch`
and `search_reply_trace.h` saved with the match's tactical-loss evidence.
Build with `EXTRA_CPPFLAGS=-DCHILO_TACTICAL_REPLAY_TRACE`, using the original
engine's compile flags and network. For example:

```bash
"$py" "$skill/scripts/trace_replies.py" \
  --trace-binary "$instrumented" --input "$analysis_dir" \
  --tables "$syzygy" --case "$case_id"
```

Omit `--tables` when the initial replay used none. The helper checks frozen
parity, emits `reply-traces.json` and tries one full-depth counterfactual
when the actual reply was reduced in the completed iteration.
For a multi-move continuation, import `run_visit` from that script and pass
`pilot_line` in UCI coordinates. Node-local overrides require matching
hooks and a frozen parity check.

For shallow searches, the complete-tree scripts `scripts/trace_depth2_games.py`
and `scripts/replay_depth2_site.py` and their C++ emitter are tracked at
`evidence/barbarossa-depth2-tree-20261125`. Read its
`experiments/barbarossa-depth2-tree.md` for the exact build and invocation.
Inspect every return on the path to the root, including checked evasions,
stand pat, SEE and delta pruning, repetition, TT bounds and cutoffs.
The older `scripts/compare_depth1_scores.py` at the tactical replay tag
supports paired depth-1 and depth-2 score comparisons for evaluator screening.
The corresponding raw NNUE or engine eval probes are a separate check.

## Interpreting examples

- A move ordered 34th can have full local depth if it is a capture. In
  round 9 at 60+1, one additional completed ply with identical ordering
  overturned a false cutoff by the defender's first reply. The report on
  `evidence/barbarossa-search-investigation-20261125` is
  `experiments/barbarossa-timed-losses-20261125.md`.
- Separate move rank, inherited alpha/beta window and local depth. A reduced
  scout that beats alpha can be searched again. A reduced scout that incorrectly
  fails low never reaches the full-depth re-search counter. Comparing matched
  full-depth replays of sampled fail-lows directly tests that blind spot.
- Rank cutoffs by first, second, third and fourth-or-later. For an ordering
  experiment record the same node type, depth, TT regime and roots for both
  variants. Report TT-move cutoffs separately. A strong aggregate first-move
  rate can coexist with a handful of decisive late misses.
- A static score can miss a pin, fork, quiet check, or attack compensation.
  Trace whether a tactical reply was present, at what local depth it was
  searched, and why its bound returned before proposing eval training.
  Keep any NNUE training cases distinct from held-out diagnostic positions.
