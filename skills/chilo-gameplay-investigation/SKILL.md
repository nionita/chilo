---
name: chilo-gameplay-investigation
description: Find and explain Chilo chess mistakes in annotated match PGNs using independent move grades, history-preserving replay, and targeted search traces. Use for lost-game analysis and recurring search or evaluation weaknesses.
---

# Investigate Chilo gameplay

Start from the archived PGN, receipt, played engine and effective options. Record
the PGN, engine, network and tablebase hashes, depth or node contract, opening
order, exact Chilo name and score orientation. Preserve castling, raw en passant,
halfmove clock and the full move history. A standalone FEN loses repetition
context. UCI searches from a clean position and from a warmed process answer
different questions.

1. Use [the screen and replay runner](scripts/analyze_gameplay.py) to find leads.
   Screen both Chilo score drops and the opponent's rising scores. Chilo can keep
   the same mistaken score after a decisive reply. Treat annotation thresholds
   as search heuristics and record how candidates were selected.
2. Check each candidate independently before the move, after it and after the
   actual reply. Reset the reference TT between visits. Prefer checks at two
   node budgets and exact tablebase outcomes where the clock, repetition and
   coverage allow. Keep mate, centipawn and WDL results distinct. Select distinct
   games and mechanisms when the user asks for a few examples.
3. Replay the frozen Chilo build at the recorded depth or node count, then
   increase the budget or hold completed depth fixed as appropriate. Compare
   cold and warmed visits when cache state matters. Record the original and
   replayed move, completed iteration, score, nodes, PV and alternative grades.
   Timed PGNs cannot reconstruct all work of an interrupted iteration.
4. Use [the reply trace](scripts/trace_replies.py) for a focused continuation.
   Verify the instrumented search against the frozen build before intervening.
   For a shallow full-tree trace, follow [the trace recipes](references/trace-and-examples.md).
   Locate the exact node and inspect rank, window, searched depth and return
   reason before attributing a miss to a particular pruning rule. If one local
   override changes the decision, grade the replacement independently.
5. Report each position by round, color, move number, played move, alternative
   and reference score change. Say which decisions reproduced and which traces
   identify a mechanism. Save selected prefixes, receipts, logs and findings so
   the evidence can survive retiring the working branch.

The selection finds examples of mechanisms. Use a representative sample with
controls if the question is how often they occur. Keep raw NNUE, QS scores and
searched scores labeled separately. A deeper reference can grade a decision and
guide a tactical trace. A raw NNUE comparison answers a different question.
