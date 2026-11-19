# Searching from a known Syzygy WDL root

Design proposal, 2026-11-18. The implementation reviewed here is Chilo at
`e39bc83` on `exp/wdl-nnue-sibling-tiebreak`. The question is whether Chilo
can use WDL files alone to avoid surrendering known outcomes while retaining
its ability to search for a way to convert. This policy has no match result.

## The idea

The job of search depends on what Chilo knows **before choosing the move**.
From an uncovered root, it must establish what it can force. A covered
position deeper in the tree is evidence for one continuation. From a root
whose legal moves can all be ranked by the table, Chilo already knows which
moves preserve the best theoretical outcome. It can spend its search budget
deciding how to play among those moves.

Consider a winning endgame with two legal continuations. One gives away the
win immediately and looks attractive to a shallow search. The other retains
the win and looks difficult to convert. A root WDL ranking can eliminate the
first move before iterative deepening. Now consider two moves that both retain
the win. The same ranking admits both. Choosing between them requires another
source of information. Chilo already has a candidate for that job in its
multi-ply NNUE-backed search.

There are two distinct claims to test. The first is mechanical: given a
complete and correctly interpreted root ranking, the engine selects a move in
the best available class. The second is empirical: spending search on those
moves helps Chilo finish more games with the desired result. A ranking can
satisfy the first claim even in a game subsequently drawn by repetition or
the fifty-move rule.

## Unknown root — what should propagate

Suppose White can capture into a tablebase loss for Black. If that capture
is legal at the root and the child result applies under the current rules,
White has a winning move. The other White moves can all draw or lose. Now put
the same capture one move deeper, after a Black decision. If Black can avoid
it and draw, the capture proves only the consequence of Black cooperating.
To establish a White win at a Black-to-move node, all legal Black replies
must leave White winning. Negamax implements these alternating choices by
negating the child value and taking the maximum over the mover's choices.

Chilo reserves a score band for this distinction. With Syzygy active,
ordinary NNUE search evaluations are clamped to **−27,999 through +27,999**.
A directly probed unconditional win supplies a lower bound of **+28,000**
and a loss an upper bound of **−28,000**. Mate has a separate, higher band.
A cutoff may return the edge of the search window. For example, if the parent
only needs to establish a score of at least +100, a child loss proving +28,000
for the parent is sufficient to return +100 as a lower bound. A later
full-window search can ask a stronger question. A small reported root score
and a large total of interior hits can therefore coexist. To diagnose an
incorrect score, trace the actual replies, windows and bound types. A hit
counter cannot identify a forced line, and a selective search can miss one.
[Score constants](../engine.h) · [Search and cutoff implementation](../search.cpp)

For this case the proposed experiment retains the current interior probes,
draw checks and alpha-beta behavior. A five-piece root outside a four-piece
limit is a useful fixture: a legal capture may enter coverage, while another
reply can keep five pieces on the board. Ranking only the covered
continuations would silently give the engine a different set of legal choices.

## Covered root — exactly what is known

Once a position is within the piece limit, a legal move cannot increase the
piece count. A capture reduces it and a promotion changes the material class.
With all the required WDL files, the resulting material classes are covered
as well. This is the sense in which the whole tree is known. In practice a
directory can hold a partial set, a probe can fail, and castling rights can
exclude a position. Piece count alone cannot establish coverage.

There is a second qualification. Syzygy WDL distinguishes win, cursed win,
draw, blessed loss and loss for the side to move under its clock-zero
convention. A cursed win is a win without the fifty-move limit that the
defender can draw under that rule. A blessed loss is the defender's side of
the same distinction. A WDL file does not encode the game's accumulated
halfmove clock or repetition history. A quiet move that retains a winning
clock-zero label can still use up the last available move before a draw.
The engine has both the table label and the real game state and should keep
them distinguishable in its decisions and diagnostics.

The bundled Fathom offers two relevant interfaces:

| Interface | Information available to Chilo |
|---|---|
| `tb_probe_wdl` | A single side-to-move WDL result. This public entry point rejects a nonzero halfmove clock. Chilo uses it at eligible interior nodes, including quiescence. |
| `tb_probe_root_wdl` | Generates legal root moves, makes each one, probes the child's WDL and negates it into the root mover's perspective. Returns ranks when all lookups succeed. Quiet moves can receive a theoretical rank through this interface. |

In the bundled root implementation, `useRule50=true` retains the five outcome
classes. The ranking loop uses the child WDL class. It does not compute a
distance to the next zeroing move or test that distance against the clock.
Passing the actual clock into this API consequently does not turn its ranks
into clock-aware conversion guarantees. Chilo should pass accurate state and
label the result accordingly. A later DTZ comparison can use
`tb_probe_root_dtz`, which explicitly uses the counter and a repetition
indicator in its ranking. [Fathom public interfaces](../third_party/fathom/tbprobe.h)
· [Bundled root ranking implementations](../third_party/fathom/tbprobe.c)

## The first experiment — rank once at the root

1. At the ordinary playing entry point, resolve a terminal root under Chilo's
   existing rules. Generate the legal moves and honor any caller restriction.
   A drawn or mated game already has its result.
2. If the policy is enabled and root material and castling rights permit it,
   ask Fathom for the WDL ranks. Match its moves to Chilo's legal moves by
   origin, destination and promotion, including en passant and all legal
   underpromotions. Fathom has already negated each result for the root mover.
   Require a complete, unambiguous mapping before filtering. On missing data
   or a mismatch, use ordinary search over the caller's full legal set.
3. Account for immediate game outcomes using the actual move and history.
   A mating move wins even when it advances the clock to 100. A move that
   immediately draws by stalemate, the fifty-move rule or a claimable
   repetition under the playing rules has a draw outcome. Distinguish the
   game's repetition rule from Chilo's recursive twofold shortcut. A draw
   available to a losing side is valuable too.
4. For the first comparison, group unconditional wins, rule draws and
   unconditional losses into three classes. Map cursed wins and blessed
   losses into the draw class, consistent with Chilo's existing WDL scoring.
   Keep the original five-way rank in diagnostics. Directly selecting the
   highest Fathom rank would introduce a second preference among rule draws.
   Away from clock zero, use the surviving ranks as theoretical guidance,
   subject to the immediate rule outcomes above. A win label alone cannot
   establish that a future draw is avoidable.
5. Keep every allowed move in the best class. At a drawn root this can admit
   several drawing moves and exclude a losing one. At a lost root with only
   losses it admits them all, leaving practical resistance to search. At a
   won root with just one preserving move it always selects that move. Assess
   equal-class moves with iterative deepening, PVS and the existing network.
   Compute the admissible set once per actual root, before the first iteration.
6. Set the initial legal fallback, preferred move and interrupted-search
   handling from the admissible set. A stop before depth one must still
   yield an admissible move once ranking succeeded. Keep the last completed
   iteration semantics. On the next game move, compute a new ranking for the
   new root and actual history.

The externally visible policy decision is which root move to play. For
diagnostics, report the selected move's theoretical WDL class alongside the
ordinary searched score, depth and PV. An NNUE score of +200 within a class
does not measure how close the engine is to converting the tablebase win.
Adding the score to 28,000 would also change the meaning of numeric bounds
and their distance from the mate band. The experiment needs no such encoding.

### What to search below a covered root

The smallest useful comparison adds only the root filter to the historical
interior-WDL engine. This isolates the value of protecting the move actually
played. Its limitation is important: below the root, ordinary search can
still hit WDL cutoffs and return identical bounds for several admissible
plans. A correct filter may therefore fix a giveaway while doing little for
conversion.

A second, independently selectable comparison would use **ordinary NNUE
search within the best root class**, suppressing interior WDL cutoffs for that
covered-root search. At an uncovered root, retain the historical interior
policy. This directly tests the stronger idea that there are two different
search tasks. The table chooses the outcome class and multi-ply search ranks
the candidate plans. Turning off interior cutoffs in this mode also allows
search to consider a theoretically inferior defensive reply or miss a
defense at finite depth. Re-ranking on each real move protects the current
decision only.

A further interpretation would constrain **both sides** at every covered
node: the defender chooses among its own best WDL replies and the attacker
searches for progress against that defense. This is a different tree again.
It may avoid PVs that rely on a defender giving up a draw, but requires
additional move rankings, including at nodes where ordinary search currently
examines few moves. Repeated WDL-preserving checks can still exhaust the
clock. This variant deserves its own measurement if the cheaper root policies
leave a reproducible failure.

Keep transposition-table semantics explicit in any variant. A root value
computed from a filtered set can differ from an unrestricted NNUE minimax
value. A score obtained with interior probes suppressed can differ from one
obtained with them active. Avoid reusing either as an unrestricted exact
entry across those contexts. This matters during normal between-move TT
reuse as well as when toggling an option. A retained legal move can still be
useful for ordering. Analysis callers requesting scores for **all** legal
roots and training callers requesting actual NNUE leaves also have distinct
contracts. Preserve their requested output and keep table labels separate
from training targets. [Search API](../engine.h) · [Root loop and TT storage](../search.cpp)

## Two positions that distinguish the claims

### Round 752 — a win surrendered in one move

After `70...Kxa5`, White to move:

```text
8/8/3R4/k1K5/4b3/8/8/8 w - - 0 71
```

White has a four-piece win with DTZ 10. The WDL-enabled player chose
`71.Kd4`, reported +0.21 at depth 13 with 25,075 hits, and eventually drew.
The position immediately after `Kd4` is a tablebase draw. After `71.Rf6`
Black instead has a tablebase loss with DTZ −9 from Black's perspective.
Both candidate moves increase the clock from zero to one. The current
interior probe declines both children. The current root loop does not use
the available WDL root ranking.

**Acceptance check:** the candidate excludes `Kd4` and admits `Rf6`. Any
other move in the winning class is an acceptable choice. This test needs
only WDL files. The DTZ values are independent diagnostic labels. The
original move and its search statistics are in round 752 of the local match
PGN at `~/Tune/futility/syzygy-wdl4-endgames-timed-20261118/run/games.pgn`.

### Round 1257 — two continuations keep the win

At the first divergence, Black to move:

```text
8/8/8/8/4k3/R7/6K1/3q4 b - - 26 81
```

Both `...Qe2+` and `...Qd2+` keep a clock-zero win for Black. The clock
becomes 27 after either check. The respective child DTZ magnitudes are 24
and 12. At 480k nodes the WDL engine chose `...Qe2+` and the NNUE-only
engine chose `...Qd2+`. A one-ply evaluation with the match net actually
favored `...Qe2+`, +281 versus +274 from Black's perspective. The preference
for `...Qd2+` emerged in multi-ply search. The depth-13 WDL scout score
equaling alpha at +372 cp does not prove equality of full-window move values.

**Acceptance check:** the WDL filter admits both moves. Record which move
each subsequent search policy chooses and whether the resulting play
converts. Requiring `...Qd2+` as a correctness assertion would give WDL
credit for distance information it does not contain.
Replay positions and common history (`git show e39bc83:experiments/evidence/wdl-nnue-sibling-tiebreak/cases.jsonl`)
· Recorded search results (`git show e39bc83:experiments/evidence/wdl-nnue-sibling-tiebreak/results.jsonl`)

## How to tell whether it helped

The historical timed comparison used the same PV-before engine, g4t4,
spsa150b, legacy NMP and RFP off, with four-piece WDL enabled on one side.
On the endgame book the WDL side scored −4.45 ± 1.60 Elo over 3,358 games
at 10+0.1. The later sibling experiment recorded 7,271 internal cutoff move
replacements and identical root move, PV, score and completed depth on all
30 diagnostic starts. Those 30 starts were selected from fifty-move failures.
They are valuable for tracing decisions and cannot estimate the frequency
of either failure mode in new games. [Historical findings](syzygy-wdl-findings.md)
· Replay protocol, hashes and results (`git show e39bc83:experiments/evidence/wdl-nnue-sibling-tiebreak/README.md`)

| Comparison | Question |
|---|---|
| Historical interior WDL versus interior WDL plus the root filter | Does protecting the played move eliminate observed WDL-class giveaways? |
| Filtered root with interior probes versus the same filtered root with ordinary NNUE search beneath it | Does deeper differentiation among admissible moves improve conversion? |
| Selected WDL policy versus ordinary NNUE-only play on a matched framework | Does the resulting policy earn more game points than the original alternative? |

Start with both positions above, their color reversals, a drawable position
with a losing alternative, a losing position with an immediate rule draw
available, a promotion position and a root whose material dependencies are
missing. Exercise mate at the clock boundary, repeated positions with real
game history, restricted-root analysis, an early stop and warm TT reuse.
For an implementation, qualify board restoration and perft alongside the
normal playing entry points. A WDL-only run with DTZ files absent should
make the same filtering decisions.

For each diagnostic root record the FEN and move history, real clock, legal
move count, per-move class, eligible move count, reason for any fallback,
selected move, completed depth, searched score, PV, nodes and elapsed time.
In game replays distinguish the first move that changes a winning label to a
draw or loss from games that retain winning labels but run out of time on
the fifty-move clock. Record actual mates, repetitions and fifty-move draws.
DTZ can annotate progress offline. Keep tablebase adjudication disabled in
conversion comparisons so the engines must finish the games themselves.

A short fixed-node comparison can expose obvious regressions or a filter
that rarely activates. A fresh paired timed comparison on a common frozen
framework measures the practical tradeoff, including root ranking cost.
Keep the sibling tie-break off when isolating root selection. The first
decision is whether Chilo can reliably avoid moves like `71.Kd4`; the
separate conversion question is whether it can finish endings where the
table keeps admitting moves like both queen checks in round 1257.

## Root filter implementation

The first experiment is implemented as `SyzygyRootFilter` with historical
interior WDL and filtering at all root halfmove clocks. See the
[fixture results and replay command](evidence/syzygy-wdl-root-filter/README.md).

The follow-up [tree filtering experiment](evidence/syzygy-wdl-tree-filter/README.md)
compares NNUE scoring below a filtered root with NNUE scoring and WDL class
filtering throughout main search.

The separate [clock-aware DTZ experiment](evidence/syzygy-dtz-root/README.md)
tests shortest winning distances at the actual playing root with ordinary
NNUE and TT reuse below it.

The [transition WDL experiment](evidence/syzygy-dtz-transition-wdl/README.md)
adds legacy interior cutoffs only when DTZ cannot rank the playing root.
