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
checks. Playing strength remains unmeasured.
