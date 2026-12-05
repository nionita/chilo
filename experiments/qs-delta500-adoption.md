# Adopt calibrated +500 quiescence delta pruning

On 2026-12-04 the operator selected +500 as the default. It prunes a
SEE-eligible capture when stand pat plus an estimated capture gain plus
500 is below alpha. The estimated gains on g4t4 are 126, 430, 430, 640
and 1270 for the captured pawn, knight, bishop, rook and queen.
Checking captures, promotions and check evasions are exempt from the
delta cutoff. The checking-capture exemption preserves normal QS depth.

The resulting UCI profile was [search-06-qs-delta500](profiles/search-06-qs-delta500.json).
It applies the rule to `8d9073f` and inherits that framework's shared
SEE values, move ordering, clock allocation, check extensions, and
partial-root defaults. The optimizer remains available at the frozen experiment checkpoint
`evidence/qs-delta500-s35nd-20261204`.

## Evidence and scope

The optimizer at `bab3ead` compared candidate margins with delta off
on the s35nd framework. +500 led at 54.67% over 300 pairs at 240,000
nodes/move. +400 scored 54.25% on the common sample. A bootstrap by
opening pair put the difference at +0.42 percentage points with a 95%
interval of [−3.58, +4.33].

The separate fastchess confirmation at 60+1 used 395 complete pairs
with a fresh seed, Adjusted allocation on both sides, one thread per
game, 24 MiB Hash, partial-root results off and tablebases disabled.
+500 scored 212 wins, 383 draws and 195 losses, for 51.08% and
+7.5 Elo. The 95% paired bootstrap interval was [−8.8, +23.8] Elo.
One unpaired draw was excluded. The stopped run resumed once after a
host reboot and the PGN tallies agreed with the final autosave.

The timed result isolates delta on the tested s35nd framework.
Current `develop` keeps its own shared SEE values and uses
SEE-gated check extensions and partial-root results. Release and
state-validation suites, depth-4 perft, a mating-capture regression,
and a normal AVX2 UCI search qualified the port. The timed interval
applies to the frozen s35nd experiment.

- [240k optimizer results](/home/nicu/fastchess/matches/chilo-qs-delta-optimizer-240k-300pairs-20261201/results.json)
- [60+1 receipt](/home/nicu/fastchess/matches/chilo-delta500-vs-off-60plus1-24h-20261202/receipt.md)
- [60+1 PGN](/home/nicu/fastchess/matches/chilo-delta500-vs-off-60plus1-24h-20261202/games.pgn), SHA-256 `ac003f49f73cf51c03c5dfff701aa9f61316faa3097d4a6fbd85ecce481ad92e`
