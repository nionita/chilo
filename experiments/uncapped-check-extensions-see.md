# SEE-gated check extensions

This experiment branches from [uncapped check extensions](uncapped-check-extensions.md)
at `635b297`. The parent match scored 49.51% (−3.39 ± 23.41 Elo, 512 games)
for extending every check against extensions off at 10+0.1.

| Policy | `CheckExtensions` | `CheckExtensionSEE` |
| --- | --- | --- |
| Off | false | false |
| All checks (default) | true | false |
| Non-negative SEE | true | true |

The gate uses the immediate material gain minus the opponent's legal exchange
gain on the moved piece's destination. The checking castle case uses the
rook's destination. The calculation runs once per eligible checking move and
the resulting extension decision follows that move across scout searches and
re-searches. The extra ply is applied at child entry, before the TT depth check.
All checking moves continue to qualify for the existing LMR exemption.

## Local evidence

The depth-one fixtures kept the extension for a safe quiet `Ra8+` (SEE 0)
and for `Rxa8+ Bxa8` (SEE 0). The same quiet `Ra8+` with `Bxa8`
available dropped the extension (SEE −500). The tests also cover a checking
castle, en passant discovery, and promotion. SEE scores were checked against
a recursive oracle using generated legal captures on the target square.

The mate probes used root scores from a standard fixed-depth search on
the frozen g4t4-64x8 network (SHA-256
`3ff2e4047e308f714e2f970fdd2146f71d26108a0491744c53b7f0417d7c1d0e`).
Each depth limit from 1 to 5 started with cleared search caches and reset
draw history. Each case ran once with unrestricted root moves and once
restricted to the sacrifice.

| Sacrifice fixture | SEE | First nominal depth with mate in two, off / all / gated | Unrestricted depth-5 nodes, off / all / gated |
| --- | ---: | --- | --- |
| `Qg8+ Rxg8 Nf7#` | −730 | 1 / 1 / 1 in both root searches | 965 / 1,425 / 1,334 |
| `Qxg8+ Rxg8 Nf7#` | −400 | 1 / 1 / 1 in both root searches | 788 / 831 / 794 |
| Color mirror `Qg1+ Rxg1 Nf2#` | −730 | 1 / 1 / 1 in both root searches | 950 / 1,295 / 1,204 |

Every unrestricted search selected the sacrificial move at each depth. At
depth one with the sacrifice forced, the all-check policy took one
extension in each case. The gated and off policies took zero. These
positions exercise three forms of the same smothered-mate motif. They show
no loss of that tactic in this search range.

The off and all-check modes matched the parent on scores, best moves, nodes
and extension counts for all 60 corresponding searches. Release and
state-validation engine and search-entry suites passed. State-validation
perft returned 197281 for start position at depth 4 and 97862 for Kiwipete
at depth 3. All three UCI settings passed handshake and mate-search smoke
checks.

## Timed evidence

All comparisons used two concurrent games and the frozen g4t4 network.
The SEE tests used `91e3b09`. The overnight run randomized the normal book
with seed `1409346426` and ended at the scheduled deadline.

| Candidate vs extensions off | Time control | Complete pairs | W–L–D | Score | Ordinary Elo |
| --- | --- | ---: | --- | ---: | ---: |
| Uncapped all checks | 10+0.1 | 256 | 159–164–189 | 49.51% | −3.39 ± 23.41 |
| SEE gate | 10+0.1 | 256 | 187–154–171 | 53.22% | +22.42 ± 25.55 |
| SEE gate | 60+1 | 30 | 18–12–30 | 55.00% | +34.86 ± 57.63 |
| SEE gate, randomized overnight | 60+1 | 233 | 132–117–217 | 51.61% | +11.19 |

The overnight autosave and PGN agree on the 233 complete pairs
with pentanomial counts `[18, 44, 89, 69, 13]`. The PGN also
contains a win from the unfinished 234th pair. The final paired
score has an approximate 95% Elo interval of [−11.32, +33.79],
using the sample variance of pair scores. The console's last periodic report
was at 231 pairs. All three SEE comparisons favored the gate. The intervals
include zero and the tests are exploratory. The 30-pair run used a subset of
the short run's openings.

Canonical run directories under `~/fastchess/matches`:

- `chilo-uncapped-checkext-vs-off-10plus01-256pairs-20261128`
- `chilo-checkext-see-vs-off-10plus01-256pairs-20261128`
- `chilo-checkext-see-vs-off-60plus1-30pairs-20261128`
- `chilo-checkext-see-vs-off-60plus1-overnight-20261128`

## Adoption

On 2026-11-29 the operator chose the SEE gate as the sole check extension
policy. [search-04-see-checks](profiles/search-04-see-checks.json) records
the new working baseline. The UCI extension selectors and their CLI
equivalents are retired. Use the original frozen binaries and launchers
for extension-policy comparisons already recorded above.

The integrated policy matched all 30 gated tactical searches on mate scores,
best moves, nodes and extension counts. Release and state-validation engine
and search-entry suites, perft, and the profile/UCI and selfplay contract
tests passed with the selectors removed.
