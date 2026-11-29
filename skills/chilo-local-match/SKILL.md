---
name: chilo-local-match
description: Prepare, launch, monitor, resume, and report local fastchess matches involving Chilo. Use for localhost timed or fixed-node games, randomized color-swapped opening pairs, external opponents such as Barbarossa, and local SPRTs.
---

# Chilo local matches

## Resolve the match

- Use the requested versions and settings. For a one-variable Chilo comparison, use the same committed framework when it supports both settings. For an external opponent, check the exact binary and its UCI declarations. Use previous receipts to recover intended settings, then verify the artifacts and effective options. Record any defaults chosen for this run.
- Check for active host runners before starting or resuming. Match preparation alone leaves the launch pending. A request to run the match authorizes launch. Respect any explicit review gate, smoke test, or concurrent workload limit.
- Use `~/fastchess/matches` for fixed-game runs and `~/fastchess/sprt-runs` for SPRTs. Create a dedicated directory. Record the source commits, effective options, time or node control, concurrency, engines' thread and hash settings, tablebases, adjudication, seed, and game cap. For a new local timed SPRT, use normalized `[0,2]` Elo and alpha/beta `0.05` unless directed otherwise.

## Freeze and launch

- Freeze the runner, engines, weights, opening book, and any used tablebases or their content hashes. Verify the inputs against `SHA256SUMS`. Qualify both engines with UCI and a bounded search. Check that the requested options work on each side.
- For randomized openings, sample without replacement from the unique normal opening book at `~/Tune/open-moves/open-moves-unique.fen`, unless the user names another book. Deduplicate normalized EPD keys, save the sampled order, and record the source hash and seed. For `N` pairs use `-rounds N -games 2` with sequential order over the frozen sample, producing `2N` games with colors swapped. Reuse exact openings when the user requests a comparison on the same sample.
- For a direct fastchess run, copy [the launcher](assets/launch.sh) into the run directory. Put the tournament arguments in `fastchess.args`, one literal argument per line, with paths absolute or relative to that run directory. Include the engine, opening, concurrency, stop, and reporting arguments. The launcher supplies the PGN, log, autosave, and resume arguments. Hash the launcher and argument file with the other frozen inputs and make `launch.sh` executable. Use existing prepared `launch.py` or frozen wrapper when the run already has one.
- Use `./launch.sh verify` and `./launch.sh start`. The launcher uses `setsid` on localhost. After launch, check `./launch.sh status`: verify the detached PID, held lock, and started games. Check that the first complete pair shares the opening and swaps colors, and that the autosave parses. For longer first games, report the verified live state and any pending autosave check. Give the operator `tail -f /absolute/run/path/launcher.log`.

## Resume or close

- Resume an interrupted run from its original absolute path with `./launch.sh resume` or its own frozen resume command. Check the runner and lock, verify hashes, and read the autosave and log before resuming. A terminal match needs no resume. Preserve any partial PGN and saved state. If no saved state exists, establish what happened before deciding how to recover.
- Report terminal status from the runner, autosave, and PGN. Give games and complete pairs, W/D/L, score and Elo with uncertainty, and any time losses or crashes. A fixed-game result applies to its opening sample and control. For questions about strength adoption, use [chilo-search-experiment](../chilo-search-experiment/SKILL.md).
