# Four-piece WDL acceptance and conversion, 2026-11-17

60 WDL/DTZ files (4320256 bytes) copied from /tmp/syzygy/4p into the existing /home/nicu/Tune/syzygy/3-piece directory. The directory now contains both 3- and 4-piece tables despite its historical name. All copied files were hash-verified and made read-only. Original three-piece transfer manifest retained; separate manifest-4-piece.json records this additive transfer. DTZ files unused.

Ten fixed starts and 100 additional deterministic legal four-piece probes match python-chess. Every test start is a WDL win for the stronger side at its initial halfmove clock zero.

Same five KBBK and five KBNK positions as the previous diagnostic. Frozen g4t4; search-01-logquiet parameters (spsa150b, legacy NMP, RFP off, original log_quiet policies); same current executable for both players; 120000 nodes/move; one sequential worker, nice 10. WDL enabled with probe_limit 4 for both sides, adjudication disabled. Natural draws and actual mate determine results. Two player-swapped deterministic games per start gave identical results; count ten distinct starts, not twenty independent trials.

| Ending | Start | Previous without TB | With four-piece WDL |
|---|---|---|---|
| KBBK | central | checkmate (17 moves) | checkmate (9 moves) |
| KBBK | edge | checkmate (10 moves) | checkmate (35 moves) |
| KBBK | corner | checkmate (4 moves) | checkmate (4 moves) |
| KBBK | distant | insufficient_material (48 moves) | checkmate (19 moves) |
| KBBK | black_material | fifty_move (50 moves) | checkmate (12 moves) |
| KBNK | central | insufficient_material (47 moves) | fifty_move (50 moves) |
| KBNK | edge | fifty_move (50 moves) | fifty_move (50 moves) |
| KBNK | corner | checkmate (5 moves) | checkmate (5 moves) |
| KBNK | distant | fifty_move (50 moves) | fifty_move (50 moves) |
| KBNK | black_material | insufficient_material (47 moves) | fifty_move (50 moves) |

KBBK: 5/5 actual mates, versus previous 3/5. KBNK: 1/5 actual mates, versus previous 1/5; four fifty-move draws. KBNK draw lines never lost reset-clock WDL winning status, but exhausted the actual fifty-move allowance. This is insufficient progress, not proof of a table-loading failure. WDL alone does not reliably solve KBNK at this budget; KBBK passed this small sample only.

Current probing remains restricted to halfmove clock zero; later hits arise at hypothetical capture/pawn transitions within search. No arbitrary-clock exact WDL or DTZ root ranking was added. Historical no-TB results use the preceding engine framework; treat them as diagnostic comparisons, not controlled strength evidence.

All moves replayed independently with python-chess; final draw/mate reasons verified. Raw games, annotated PGN, settings, executable/net hashes, probe checks and transfer receipt retained here. No engine changes, training or strength match launched.
