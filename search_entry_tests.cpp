// Compile search in this test translation unit to exercise entry paths directly
// and count external work without adding instrumentation to production APIs.
#include "engine.h"
#include <cstdlib>
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>

void countedDoMove(Position&, const Move&, UndoState&);
int countedEvaluate(const Position&);
int countedAccumulatorEvaluate(const Position&, const NnueAccumulator&);
void countedInitAccumulator(const Position&, NnueAccumulator&);
bool countedSyzygyEligible(const Position&);
SyzygyWdl countedSyzygyProbe(const Position&);
#define doMove countedDoMove
#define evaluate countedEvaluate
#define evaluateWithAccumulator countedAccumulatorEvaluate
#define initNnueAccumulator countedInitAccumulator
#define syzygyEligible countedSyzygyEligible
#define probeSyzygyWdl countedSyzygyProbe
#include "search.cpp"
#undef doMove
#undef evaluate
#undef evaluateWithAccumulator
#undef initNnueAccumulator
#undef syzygyEligible
#undef probeSyzygyWdl

namespace {
int evalCalls = 0, initCalls = 0, eligibilityCalls = 0, probeCalls = 0;
bool forceEligible = false, inspectHistory = false, stopOnEval = false;
int resetEvaluations = 0;
bool observeCheckedQs = false;
uint64_t checkedQsKey = 0;
int checkedQsEvalCalls = 0, checkedQsTbCalls = 0;
std::vector<uint32_t> checkedQsMoves;
void require(bool ok, const char* why) { if (!ok) throw std::runtime_error(why); }
void inspectEvalHistory(const Position& pos) {
    if (observeCheckedQs && pos.state.hashKey == checkedQsKey) ++checkedQsEvalCalls;
    if (stopOnEval) activeSearch->stopRequested.store(true);
    if (!inspectHistory) return;
    require(activeSearch->drawHistory[activeSearch->lastValid] == pos.state.hashKey,
            "QS evaluation must see the current position in history");
    if (pos.state.halfMove == 0) {
        ++resetEvaluations;
        require(activeSearch->lastIrreversible == activeSearch->lastValid,
                "QS irreversible move must reset the history boundary");
    }
}
void counters() { evalCalls = initCalls = eligibilityCalls = probeCalls = 0; resetEvaluations = 0; }
void setup(const Position& p, bool tb = false) {
    clearSearchCaches();
    activeSearch->tt.resize(activeSearch->ttEntries);
    activeSearch->stopRequested.store(false);
    activeSearch->nodesSearched = activeSearch->nodeLimit = 0;
    activeSearch->useDeadline = false;
    activeSearch->useSyzygy = tb;
    activeSearch->nullDepth = 0;
    activeSearch->searchParameters = SearchParameters{};
    // Individual fixtures enable the checking options when examining them.
    activeSearch->searchParameters.qsFrontierChecks = false;
    activeSearch->searchParameters.checkExtensions = false;
    activeSearch->isolateTranspositionTable = false;
    forceEligible = tb;
    inspectHistory = stopOnEval = observeCheckedQs = false;
    resetDrawHistory(p);
    counters();
}
void repeatCurrent(const Position& p, int occurrences = 2) {
    // Fixtures isolate the history lookup from move generation.
    for (int i = 1; i < occurrences; ++i) {
        appendDrawHistory(p.state.hashKey ^ 1, false, true);
        appendDrawHistory(p.state.hashKey, false, true);
    }
}
int enter(Position& p, int depth, SearchLeaf& leaf, SearchStats& stats,
          int beta = INF_SCORE, int alpha = -INF_SCORE) {
    SearchNnueState state;
    initSearchNnueState(p, state);
    counters();
    uint64_t nodes = 0;
    Move pv[MAX_SEARCH_DEPTH + 1][MAX_SEARCH_DEPTH];
    int lengths[MAX_SEARCH_DEPTH + 1] = {};
    if (depth < 0) return quiescence(p, state, 1, 0, alpha, beta, nodes, stats, &leaf);
    const bool extendCheck = canExtendCheck(depth, 1) && inCheck(p, p.state.sideToMove);
    return alphaBeta(p, state, depth, 1, 0, alpha, beta, false, false,
                     activeSearch->nullDepth == 0, nodes, stats, pv, lengths, &leaf, extendCheck);
}
void testDrawBeforeWork() {
    for (bool tb : {false, true}) for (bool stopped : {false, true})
    for (bool repetition : {false, true}) for (int depth : {-1, 0, 2}) {
        auto p = parseFEN("7k/8/8/8/8/8/8/R1K5 w - - 0 1");
        if (!repetition) p.state.halfMove = 100;
        setup(p, tb);
        if (repetition) repeatCurrent(p, 3);
        storeTT(searchTTKey(p), 10, 1, 1234, TT_EXACT, Move{});
        activeSearch->stopRequested.store(stopped);
        SearchLeaf leaf; SearchStats stats{};
        require(enter(p, depth, leaf, stats) == 0, "entry draw score");
        require(leaf.valid && leaf.terminal && leaf.score == 0, "terminal draw payload");
        require(evalCalls == 0 && eligibilityCalls == 0 && probeCalls == 0, "draw must precede NNUE and TB eligibility/probe");
    }
    // A non-draw stopped node may evaluate, but cannot enter TB processing.
    auto p = parseFEN("7k/8/8/8/8/8/8/R1K5 w - - 0 1");
    for (int depth : {-1, 0, 2}) {
        setup(p, true); activeSearch->stopRequested.store(true);
        SearchLeaf leaf; SearchStats stats{}; enter(p, depth, leaf, stats);
        require(evalCalls > 0 && eligibilityCalls == 0 && probeCalls == 0, "stop must precede TB");
        require(leaf.valid && !leaf.terminal && leaf.score == evaluate(p), "raw stopped payload");
    }
}
void testSearchRepetitionScope() {
    auto pos = parseFEN("7k/8/8/8/8/8/8/R1K5 w - - 0 1");
    const auto key = pos.state.hashKey;
    const auto draw = [&] {
        SearchLeaf leaf;
        int score = -1;
        const bool result = searchEntryDraw(pos, 4, &leaf, score);
        if (result) require(score == 0 && leaf.valid && leaf.terminal, "search repetition is a draw");
        return result;
    };

    setup(pos);
    for (int i = 1; i <= 4; ++i)
        appendDrawHistory(i == 4 ? key : key ^ static_cast<uint64_t>(i), false, i <= 2);
    require(hasRepetition(pos, 2) && !draw(), "real-history first occurrence requires threefold");
    for (int i = 5; i <= 8; ++i)
        appendDrawHistory(i == 8 ? key : key ^ static_cast<uint64_t>(i), false, false);
    require(draw(), "mixed real and searched history counts all three occurrences");

    setup(pos);
    for (int i = 1; i <= 4; ++i)
        appendDrawHistory(i == 4 ? key : key ^ static_cast<uint64_t>(i), false, false);
    require(!draw(), "first occurrence at the root still requires threefold");

    auto other = parseFEN("7k/8/8/8/8/8/8/1RK5 w - - 0 1");
    setup(other);
    for (int i = 1; i <= 6; ++i)
        appendDrawHistory(i == 2 || i == 6 ? key : key ^ static_cast<uint64_t>(i), false, false);
    require(draw(), "twofold strictly below the root is a search cycle");
    int score = -1;
    require(!searchEntryDraw(pos, 0, nullptr, score, false),
            "root adjudication still requires threefold");
    activeSearch->nullDepth = 1;
    require(!draw(), "synthetic null search ignores repetition");
}

void testHorizonTt() {
    auto p = parseFEN("7k/8/8/8/8/8/8/R1K5 w - - 0 1");
    for (bool tb : {false, true}) {
        setup(p, tb);
        storeTT(searchTTKey(p), 10, 1, 1234, TT_EXACT, Move{});
        SearchLeaf leaf; SearchStats stats{};
        require(enter(p, 0, leaf, stats) == (tb ? SEARCH_TB_SCORE : 1234), "horizon TT cutoff retains TB bounds");
        require(stats.qsTt.probes == 1 && stats.qsTt.hits == 1 && stats.tt.probes == 0,
                "only the QS horizon counts the depth-zero TT hit");
        require(evalCalls == 0 && !leaf.valid, "TT horizon has no fabricated evaluation payload");
        require(tb ? probeCalls == 1 : probeCalls == 0, "TB must precede horizon TT cutoff");
    }
}
// Exhaust all legal recaptures on the target square. Each side can stop
// exchanging, as in SEE. This uses move generation instead of SEE's attack map.
int legalRecaptureGain(Position& pos, int target) {
    Move moves[MAX_MOVES];
    const int count = genLegalNoisyMoves(pos, moves);
    int best = 0;
    for (int i = 0; i < count; ++i) {
        const Move move = moves[i];
        if (move.to() != target || !isCaptureMove(pos, move)) continue;
        const int gain = moveValueGuess(capturedPieceForMove(pos, move)) + promotionGain(move);
        UndoState state;
        doMove(pos, move, state);
        best = std::max(best, gain - legalRecaptureGain(pos, target));
        undo(pos, move, state);
    }
    return best;
}

void testSeeShortcutBoundaries() {
    struct Fixture {
        const char* name;
        const char* fen;
        const char* move;
        int gainVersusOccupant;
        int expectedSee;
    };
    const Fixture fixtures[] = {
        {"favorable capture with a recapture", "4k3/8/2p5/3r4/4P3/8/8/4K3 w - - 0 1", "e4d5", 1, 400},
        {"equal exchange", "8/8/8/8/8/4k3/4r3/4R1K1 w - - 0 1", "e1e2", 0, 0},
        {"small gain with no recapture", "4k3/8/8/8/8/8/4p3/4R1K1 w - - 0 1", "e1e2", -1, 100},
        {"poisoned capture", "8/8/8/8/7b/4k3/4r3/4Q1K1 w - - 0 1", "e1e2", -1, -400},
        {"black promotion recapture", "7k/8/8/8/8/8/5p2/K5qR w - - 0 1", "h1g1", 1, -400},
        {"white promotion recapture", "k5Qr/5P2/8/8/8/8/8/7K b - - 0 1", "h8g8", 1, -400},
    };
    for (const auto& fixture : fixtures) {
        const auto pos = parseFEN(fixture.fen);
        Move move;
        require(parseUCIMove(pos, fixture.move, move), fixture.name);
        const auto info = makeSeeMoveInfo(pos, move);
        const int difference = info.gain - info.occupyingValue;
        require((difference > 0) - (difference < 0) == fixture.gainVersusOccupant, fixture.name);
        const int full = staticExchangeEval(pos, move);
        require(full == fixture.expectedSee, fixture.name);
        if (staticExchangeEvalIsNonNegative(pos, move) != (full >= 0))
            throw std::runtime_error(std::string("fast SEE sign mismatch: ") + fixture.name);
    }
}

void testSeePruningPredicate() {
    // A synthetic knight pin and two positions from the depth-2 loss replay.
    for (const auto& [fen, notation] : {
            std::pair{"4k3/4n3/8/5p2/8/8/2B5/K3R3 w - - 0 1", "c2f5"},
            std::pair{"3rr3/5p1k/1ppq2p1/p1n4p/P1Pb3P/B4BP1/2Q2P1K/3R1R2 w - - 1 18", "f3h5"},
            std::pair{"6R1/p3Q3/1p2r1p1/4kp2/3p4/7P/6K1/2q5 w - - 8 46", "g8g6"}}) {
        auto pos = parseFEN(fen);
        Move move;
        require(parseUCIMove(pos, notation, move), "pinned recapture fixture");
        auto child = pos;
        UndoState state;
        doMove(child, move, state);
        const int gain = moveValueGuess(capturedPieceForMove(pos, move)) + promotionGain(move);
        const int reference = gain - legalRecaptureGain(child, move.to());
        require(reference == 100, "legal exchange oracle wins the pawn");
        require(staticExchangeEval(pos, move) == reference,
                "SEE must not count a recapture that exposes its own king");
        require(staticExchangeEvalIsNonNegative(pos, move),
                "fast SEE must retain a capture whose only recapturer is pinned");
    }

    // Exercise both the acceptance shortcut and its full-SEE fallback on
    // legitimate moves from deterministic games, with either color to move.
    std::mt19937 random(20261124);
    size_t nonnegative = 0, negative = 0;
    for (int game = 0; game < 16; ++game) {
        auto pos = parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
        for (int ply = 0; ply < 64; ++ply) {
            Move moves[MAX_MOVES];
            const int count = genLegalMoves(pos, moves);
            if (count == 0) break;
            for (int i = 0; i < count; ++i) {
                const Move move = moves[i];
                if (!isCaptureMove(pos, move) && move.promotion() == EMPTY) continue;
                const bool nonnegativeSee = staticExchangeEval(pos, move) >= 0;
                require(staticExchangeEvalIsNonNegative(pos, move) == nonnegativeSee,
                        "fast SEE and full SEE disagree on a legal tactical move");
                if (nonnegativeSee) ++nonnegative;
                else ++negative;
            }
            UndoState state;
            doMove(pos, moves[random() % static_cast<unsigned>(count)], state);
        }
    }
    require(negative >= 100 && nonnegative >= 100, "SEE corpus must cover both signs");
}

void testQuiescenceStalemate() {
    auto parent = parseFEN("k7/8/2K5/1Q6/8/8/6PP/8 w - - 0 1");
    Move move{};
    require(parseUCIMove(parent, "b5b6", move), "stalemate move fixture");
    auto child = parent;
    UndoState undoState;
    doMove(child, move, undoState);
    require(isStalemate(child), "Qb6 produces stalemate");
    for (const auto& window : {std::pair{-INF_SCORE, INF_SCORE}, std::pair{-10001, -10000},
                               std::pair{1, 2}}) {
        setup(child);
        SearchLeaf leaf;
        SearchStats stats{};
        require(enter(child, -1, leaf, stats, window.second, window.first) == 0,
                "QS stalemate returns zero even outside the window");
        require(leaf.valid && leaf.terminal && !leaf.inCheck && leaf.score == 0,
                "QS stalemate leaf");
    }
    setup(child);
    storeTT(searchTTKey(child), 1, 1, -900, TT_EXACT, Move{});
    SearchLeaf leaf;
    SearchStats stats{};
    require(enter(child, 0, leaf, stats) == 0 && leaf.valid && leaf.terminal,
            "stalemate takes precedence over horizon TT cutoff");

    for (int depth : {1, 2}) {
        setup(parent);
        SearchLimits limits{depth, 0, nullptr, nullptr};
        limits.restrictRootMove = true;
        limits.rootMove = move;
        const auto result = searchBestMove(parent, limits);
        require(result.completed && result.depth == depth && result.score == 0,
                "forced Qb6 is a draw from both search depths");
    }
}
void testMateAndEscapableCheck() {
    for (bool tb : {false, true}) for (bool stopped : {false, true})
    for (int depth : {-1, 0, 2}) for (bool mate : {false, true}) {
        auto p = parseFEN(mate ? "7k/5K2/8/8/8/8/8/7R b - - 100 1"
                              : "7k/8/5K2/8/8/8/8/7R b - - 100 1");
        setup(p, tb); activeSearch->stopRequested.store(stopped);
        SearchLeaf leaf; SearchStats stats{};
        const int score = enter(p, depth, leaf, stats);
        require(mate ? score == -SEARCH_MATE_SCORE + 1 : score == 0, "mate precedence / checked draw");
        require(leaf.valid && leaf.terminal && leaf.inCheck, "checked terminal payload");
        require(evalCalls == 0 && eligibilityCalls == 0 && probeCalls == 0, "boundary must avoid NNUE and TB");
    }
}
void testCheckedQuiescenceEvasions() {
    auto checked = parseFEN("7k/8/8/p7/Qb6/5N2/8/4K3 w - - 0 1");
    require(inCheck(checked, WHITE), "checked QS fixture");
    Move legal[MAX_MOVES], sacrifice, block;
    const int count = genLegalMoves(checked, legal);
    require(parseUCIMove(checked, "a4b4", sacrifice) && staticExchangeEval(checked, sacrifice) < 0,
            "fixture includes a negative-SEE capture evasion");
    require(parseUCIMove(checked, "f3d2", block) && !isCaptureMove(checked, block),
            "fixture includes a quiet interposition");
    std::vector<uint32_t> expected;
    for (int i = 0; i < count; ++i) expected.push_back(legal[i].bits);
    std::sort(expected.begin(), expected.end());

    const auto observe = [&](bool tables) {
        setup(checked, tables);
        checkedQsKey = checked.state.hashKey;
        checkedQsEvalCalls = checkedQsTbCalls = 0;
        checkedQsMoves.clear();
        observeCheckedQs = true;
    };
    for (int depth : {-1, 0}) {
        observe(false);
        if (depth == 0) storeTT(searchTTKey(checked), 10, 1, 1234, TT_EXACT, Move{});
        SearchLeaf leaf;
        SearchStats stats{};
        // Even a high alpha must allow the losing capture and quiet block.
        enter(checked, depth, leaf, stats, 10001, 10000);
        std::sort(checkedQsMoves.begin(), checkedQsMoves.end());
        require(checkedQsMoves == expected, "checked QS must search every evasion without a beta cutoff");
        require(checkedQsEvalCalls == 0 && stats.qcheckNodes > 0, "checked QS must not evaluate stand pat");
    }

    observe(false);
    SearchLeaf leaf;
    SearchStats stats{};
    enter(checked, -1, leaf, stats, -10000);
    require(checkedQsMoves.size() == 1 && stats.qcheckNodes > 0 && checkedQsEvalCalls == 0,
            "checked QS must search an evasion before an ordinary beta cutoff");

    observe(true);
    SearchStats tableStats{};
    // The tablebase spy returns a win; the original entry would exit without making a move.
    enter(checked, -1, leaf, tableStats, -10000);
    require(!checkedQsMoves.empty() && checkedQsTbCalls == 0 && checkedQsEvalCalls == 0,
            "checked QS must bypass tablebase cutoffs and stand pat at the checked node");

    observe(false);
    activeSearch->stopRequested.store(true);
    leaf.valid = true;
    SearchStats stoppedStats{};
    require(enter(checked, -1, leaf, stoppedStats) == -INF_SCORE && !leaf.valid &&
            checkedQsMoves.empty() && checkedQsEvalCalls == 0,
            "interrupted checked QS must abort without returning a static score");
    observeCheckedQs = false;

    auto mate = parseFEN("7k/5K2/8/8/8/8/8/7R b - - 0 1");
    setup(mate);
    SearchStats mateStats{};
    require(enter(mate, -1, leaf, mateStats) == -SEARCH_MATE_SCORE + 1 &&
            leaf.valid && leaf.terminal && leaf.inCheck && evalCalls == 0,
            "checked QS returns checkmate without evaluating a position with no evasions");
}

void testFrontierChecks() {
    const std::pair<const char*, const char*> fixtures[] = {
        {"r2r1n1k/6bp/3N1np1/4p3/2Q1P3/1PN2BPP/P1q2P2/3R2K1 w - - 7 22", "d6f7"},
        {"4k3/8/8/8/4B3/8/8/K3R3 w - - 0 1", "e4b7"},
        {"5k2/8/8/8/8/8/8/4K2R w K - 0 1", "e1g1"},
    };
    for (const auto& [fen, uci] : fixtures) {
        auto p = parseFEN(fen);
        const auto key = p.state.hashKey;
        Move expected{};
        require(parseUCIMove(p, uci, expected), "frontier fixture move is legal");
        for (bool enabled : {false, true}) {
            Move moves[MAX_MOVES];
            bool checks[MAX_MOVES];
            SearchStats stats{};
            bool* flags = enabled ? checks : nullptr;
            const int count = generateQuiescenceMoves(p, moves, flags, false, stats);
            orderQSMoves(p, moves, count, flags);
            bool found = false;
            for (int i = 0; i < count; ++i) {
                if (moves[i].bits == expected.bits) {
                    found = true;
                    require(enabled && checks[i], "check classification survives QS ordering");
                }
            }
            require(found == enabled, "quiet check must appear only at the enabled frontier");
            require(positionToFEN(p) == fen && p.state.hashKey == key, "check generation restores position");
        }
    }

    auto checked = parseFEN("r2r1nk1/6bp/3N1np1/4p3/2Q1P3/1PN2BPP/P1q2P2/3R2K1 b - - 6 21");
    for (bool enabled : {false, true}) {
        setup(checked);
        activeSearch->searchParameters.qsFrontierChecks = enabled;
        SearchLeaf leaf;
        SearchStats stats{};
        enter(checked, 0, leaf, stats);
        require(stats.qcheckNodes > 0 && (stats.qFrontierChecksSearched > 0) == enabled,
                "initial QS check evasion preserves the frontier allowance");
    }
}

void testCheckExtensions() {
    auto checked = parseFEN("r2r1nk1/6bp/3N1np1/4p3/2Q1P3/1PN2BPP/P1q2P2/3R2K1 b - - 6 21");
    auto unchecked = parseFEN("r2r1nk1/2Q3bp/3N1np1/4p3/4P3/1PN2BPP/P1q2P2/3R2K1 w - - 5 21");
    setup(checked);
    require(!canExtendCheck(0, 2), "disabled extension leaves depth alone");
    activeSearch->searchParameters.checkExtensions = true;
    require(!canExtendCheck(0, 0), "the root never extends");
    require(canExtendCheck(0, 2), "a checked horizon can extend");
    require(!canExtendCheck(MAX_SEARCH_DEPTH - 2, 2), "extensions stay within the PV stack");

    for (bool atRoot : {false, true}) {
        auto p = atRoot ? checked : unchecked;
        for (bool enabled : {false, true}) {
            setup(p);
            SearchLimits limits{};
            limits.depth = 1;
            limits.parameters.checkExtensions = enabled;
            limits.restrictRootMove = true;
            require(parseUCIMove(p, atRoot ? "g8h8" : "c7c4", limits.rootMove), "extension fixture root move");
            const auto before = positionToFEN(p);
            const auto result = searchBestMove(p, limits);
            const bool extends = enabled && !atRoot;
            require(result.completed && result.depth == 1 && (result.stats.checkExtensions > 0) == extends,
                    "the checked child extends while the checked root stays at nominal depth");
            require((result.pvLength > 1) == extends && positionToFEN(p) == before,
                    "real check extension preserves an extra regular ply and restores position");
        }
    }

    // Rf8+ Qxf8+ Qxf8+ forces three checked nodes below the root.
    auto counterchecks = parseFEN("2K3k1/6qr/5R2/8/8/5Q2/8/5b2 w - - 0 1");
    setup(counterchecks);
    SearchLimits chainLimits{};
    chainLimits.depth = 1;
    chainLimits.restrictRootMove = true;
    require(parseUCIMove(counterchecks, "f6f8", chainLimits.rootMove), "countercheck fixture root move");
    const auto chain = searchBestMove(counterchecks, chainLimits);
    require(chain.completed && chain.depth == 1 && chain.stats.checkExtensions >= 3 && chain.pvLength >= 4 &&
            moveToUCI(chain.pv[1]) == "g7f8" && moveToUCI(chain.pv[2]) == "f3f8",
            "the third checked node on a line still extends at the horizon");

    setup(checked);
    SearchLimits rootLimits{};
    rootLimits.depth = 1;
    const auto root = searchBestMove(checked, rootLimits);
    const auto rootKey = searchTTKey(checked);
    require(root.completed && ttEntry(rootKey).key == rootKey && ttEntry(rootKey).depth == 1,
            "store the checked root at nominal depth");

    for (int storedDepth : {0, 1}) {
        setup(checked);
        const auto key = searchTTKey(checked);
        activeSearch->searchParameters.checkExtensions = true;
        require(searchTTKey(checked) == key, "check extensions do not affect the TT key");
        constexpr int cachedScore = 1234;
        storeTT(key, storedDepth, 1, cachedScore, TT_EXACT, Move{});
        SearchStats stats{};
        SearchLeaf leaf{};
        const int score = enter(checked, 0, leaf, stats);
        require(stats.checkExtensions == 1 && stats.tt.hits == 1,
                "checked horizon probes the regular TT after extending");
        if (storedDepth == 1) {
            require(score == cachedScore && evalCalls == 0, "effective-depth TT entry cuts off");
        } else {
            require(evalCalls > 0, "a TT entry one ply too shallow cannot cut off");
            require(ttEntry(key).key == key && ttEntry(key).depth == 1, "store the effective depth");
        }
    }

    auto mate = parseFEN("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1");
    setup(mate);
    SearchLimits limits{};
    limits.depth = 1;
    limits.parameters.checkExtensions = false;
    limits.parameters.qsFrontierChecks = false;
    searchBestMove(mate, limits);
    const auto key = searchTTKey(checked);
    for (bool enabled : {true, false}) {
        storeTT(key, 1, 1, 1234, TT_EXACT, Move{});
        searchBestMove(mate, limits);
        require(ttEntry(key).flag == TT_EXACT, "reused context keeps entries within one setting");
        limits.parameters.checkExtensions = enabled;
        searchBestMove(mate, limits);
        require(ttEntry(key).flag == TT_NONE, "option changes invalidate earlier TT entries");
    }
    limits.parameters.checkExtensions = true;
    searchBestMove(mate, limits);
    storeTT(key, 1, 1, 1234, TT_EXACT, Move{});
    limits.parameters.checkExtensionSEE = true;
    searchBestMove(mate, limits);
    require(ttEntry(key).flag == TT_NONE, "changing the SEE gate invalidates earlier TT entries");
}

void testSeeGatedCheckExtensions() {
    struct Fixture {
        const char* fen;
        const char* move;
        int expectedSEE;
        bool mateSacrifice = false;
    };
    const Fixture fixtures[] = {
        {"7k/8/8/8/8/8/8/R3K3 w - - 0 1", "a1a8", 0},
        {"7k/1b6/8/8/8/8/8/R3K3 w - - 0 1", "a1a8", -500},
        {"r6k/1b6/8/8/8/8/8/R3K3 w - - 0 1", "a1a8", 0},
        {"5k2/8/8/8/8/8/8/4K2R w K - 0 1", "e1g1", 0},
        {"4k3/8/8/3pP3/8/8/8/K3R3 w - d6 0 1", "e5d6", 100},
        {"7k/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8q", 800},
        {"5r1k/6pp/7N/8/2Q5/8/8/K7 w - - 0 1", "c4g8", -730, true},
        {"5rnk/6pp/7N/8/2Q5/8/8/K7 w - - 0 1", "c4g8", -400, true},
        {"k7/8/8/2q5/8/7n/6PP/5R1K b - - 0 1", "c5g1", -730, true},
    };
    for (const auto& fixture : fixtures) {
        auto pos = parseFEN(fixture.fen);
        const auto before = positionToFEN(pos);
        Move move{};
        require(parseUCIMove(pos, fixture.move, move), "checking SEE fixture move");
        const Piece captured = capturedPieceForMove(pos, move);
        auto child = pos;
        UndoState state;
        doMove(child, move, state);
        require(inCheck(child, child.state.sideToMove), "fixture move gives check");
        const int target = move.isCastle() ? move.to() - 1 : move.to();
        const int reference = moveValueGuess(captured) + promotionGain(move) - legalRecaptureGain(child, target);
        if (reference != fixture.expectedSEE) {
            throw std::runtime_error(std::string("unexpected legal checking SEE in ") + fixture.fen +
                                     ": " + std::to_string(reference));
        }
        require(checkingMoveSEE(child, move, captured) == reference, "checking move SEE matches legal captures");

        for (bool enabled : {false, true}) {
            setup(pos);
            SearchLimits limits{};
            limits.depth = 1;
            limits.parameters.checkExtensions = enabled;
            limits.parameters.checkExtensionSEE = true;
            limits.restrictRootMove = true;
            limits.rootMove = move;
            const auto result = searchBestMove(pos, limits);
            require(result.completed && result.depth == 1 && positionToFEN(pos) == before,
                    "checking SEE fixture search completes and restores the board");
            require((result.stats.checkExtensions > 0) == (enabled && reference >= 0),
                    "apply the extension only to non-negative SEE checks when enabled");
        }

        if (fixture.mateSacrifice) {
            for (bool restricted : {false, true}) {
                setup(pos);
                SearchLimits limits{};
                limits.depth = 5;
                limits.parameters.checkExtensionSEE = true;
                limits.restrictRootMove = restricted;
                limits.rootMove = move;
                const auto result = searchBestMove(pos, limits);
                require(result.completed && isMateScore(result.score) && result.score > 0 &&
                        mateDistancePlies(result.score) == 3,
                        "SEE-gated extensions still find the sacrificial mate in two");
            }
        }
    }
}

void testQuiescenceHistory() {
    auto p = parseFEN("7k/8/5K2/8/8/8/8/7R b - - 10 1");
    setup(p);
    Move move{}; require(parseUCIMove(p, "h8g8", move), "quiet evasion fixture");
    auto child = p; UndoState u; doMove(child, move, u);
    activeSearch->drawHistory[0] ^= 1; // The starting checked position itself has not repeated.
    appendDrawHistory(child.state.hashKey, false, false);
    appendDrawHistory(p.state.hashKey, false, false);
    const auto before = positionToFEN(p); const auto history = getDrawHistoryState();
    for (int beta : {-1, INF_SCORE}) {
        SearchLeaf leaf; SearchStats stats{};
        require(enter(p, -1, leaf, stats, beta) == (beta < 0 ? beta : 0), "QS quiet evasion reaches repeated position");
        require(stats.qMovesSearched == 1 && leaf.valid && leaf.terminal && leaf.pos.state.hashKey == child.state.hashKey,
                "QS repeated evasion leaf");
        require(evalCalls == 0, "QS repeated child avoids inference");
        auto after = getDrawHistoryState();
        require(positionToFEN(p) == before && after.lastValid == history.lastValid &&
                after.lastReal == history.lastReal && after.lastIrreversible == history.lastIrreversible,
                "QS repetition return restores position/history");

    }
    DrawHistoryState after{};
    // Captures and quiet promotions reset the boundary. The first child is
    // out of check so the stopped search can still exercise its static leaf.
    for (bool stopped : {false, true}) for (const char* fen : {"7k/r7/8/8/8/8/8/R1K5 w - - 10 1",
                            "8/P6k/8/8/8/8/8/2K5 w - - 10 1"}) {
        p = parseFEN(fen); setup(p); inspectHistory = true; stopOnEval = stopped;
        const auto initial = positionToFEN(p); const auto h = getDrawHistoryState();
        SearchLeaf retained; SearchStats st{}; enter(p, -1, retained, st);
        require(resetEvaluations > 0, "QS must exercise irreversible child evaluations");
        after = getDrawHistoryState();
        require(positionToFEN(p) == initial && after.lastValid == h.lastValid &&
                after.lastReal == h.lastReal && after.lastIrreversible == h.lastIrreversible,
                "QS irreversible moves restore all history indices");
    }
    inspectHistory = false;
}
void testNullSubtrees() {
    for (int depth : {-1, 0, 2}) {
        auto p = parseFEN("7k/8/8/8/8/8/8/R1K5 w - - 100 1");
        setup(p, true); repeatCurrent(p);
        activeSearch->nullDepth = 1; activeSearch->stopRequested.store(true);
        SearchLeaf leaf; SearchStats stats{};
        enter(p, depth, leaf, stats);
        require(evalCalls > 0 && leaf.valid && !leaf.terminal, "synthetic null clock/history cannot claim draw");
        require(probeCalls == 0 && eligibilityCalls == 0, "stopped null subtree skips TB");
    }
    auto p = parseFEN("7k/8/8/8/8/8/8/R1K5 w - - 0 1");
    setup(p, true); activeSearch->nullDepth = 1;
    SearchLeaf leaf; SearchStats stats{}; enter(p, -1, leaf, stats);
    require(evalCalls > 0 && probeCalls == 0 && eligibilityCalls == 0, "running null subtree skips TB");
    setup(p, true); SearchLeaf ordinary; SearchStats ordinaryStats{}; enter(p, -1, ordinary, ordinaryStats);
    require(probeCalls == 1 && ordinaryStats.tbHits == 1, "TB test spy must be active outside null subtree");
}
void testEnPassantHash() {
    struct Fixture {
        const char* fen;
        bool legalCapture;
    };
    const Fixture fixtures[] = {
        {"8/p6p/1p3kp1/2p5/1P1nQp1q/P7/6R1/6K1 b - b3 0 44", false}, // No capturing pawn.
        {"k3r3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", false},            // Pinned pawn.
        {"7k/8/8/r4pPK/8/8/8/8 w - f6 0 1", false},                // Both pawns shield the king.
        {"k3r3/8/8/2PpP3/8/8/8/4K3 w - d6 0 1", true},            // One of two capturers is pinned.
        {"7k/8/8/3pP3/4K3/8/8/8 w - d6 0 1", true},               // Capture evades check.
        {"7k/8/8/8/3pP3/8/8/K7 b - e3 0 1", true},                // Black can capture.
    };
    for (const auto& fixture : fixtures) {
        auto pos = parseFEN(fixture.fen);
        auto withoutTarget = pos;
        withoutTarget.state.enPassant = -1;
        require((computeHash(withoutTarget) != pos.state.hashKey) == fixture.legalCapture,
                "only legal en passant captures affect the hash");
        require(positionToFEN(pos) == fixture.fen, "FEN retains the en passant target");

        Move moves[MAX_MOVES];
        const int count = genLegalMoves(pos, moves);
        bool generatedCapture = false;
        const auto before = pos;
        for (int i = 0; i < count; ++i) {
            generatedCapture |= moves[i].isEnPassant();
            UndoState state;
            doMove(pos, moves[i], state);
            require(hashConsistent(pos), "ordinary move removes the en passant hash");
            undo(pos, moves[i], state);
            require(positionsEqual(pos, before), "undo restores the en passant position");
        }
        require(generatedCapture == fixture.legalCapture, "hash agrees with legal en passant moves");
        NullMoveState nullState;
        doNullMove(pos, nullState);
        require(pos.state.enPassant == -1 && hashConsistent(pos), "null move removes the en passant hash");
        undoNullMove(pos, nullState);
        require(positionsEqual(pos, before), "null undo restores the en passant position");
    }

    for (bool pinned : {false, true}) {
        auto pos = parseFEN(pinned ? "k3r3/3p4/8/4P3/8/8/8/4K3 b - - 0 1"
                                   : "7k/3p4/8/4P3/8/8/8/K7 b - - 0 1");
        const auto before = pos;
        Move push{};
        require(parseUCIMove(pos, "d7d5", push) && push.isDoublePush(), "double-push fixture");
        UndoState state;
        doMove(pos, push, state);
        auto withoutTarget = pos;
        withoutTarget.state.enPassant = -1;
        require(pos.state.enPassant != -1 && hashConsistent(pos) &&
                (pos.state.hashKey == computeHash(withoutTarget)) == pinned,
                "double push hashes only a legal capture");
        undo(pos, push, state);
        require(positionsEqual(pos, before), "double-push undo restores the original key");
    }
}

void testThreefoldAfterDoublePush() {
    struct Fixture {
        const char* fen;
        const char* cycle[4];
    };
    // The two positions where Fastchess warned about a PV past threefold.
    const Fixture fixtures[] = {
        {"8/p6p/1p3kp1/2p5/1P1nQp1q/P7/6R1/6K1 b - b3 0 44", {"f6g7", "e4b7", "g7f6", "b7e4"}},
        {"8/2R5/7k/4pp2/P4n1b/1N6/8/4rBK1 b - a3 0 47", {"f4e2", "g1g2", "e2f4", "g2g1"}},
    };
    for (const auto& fixture : fixtures) {
        auto pos = parseFEN(fixture.fen);
        setup(pos);
        for (int i = 0; i < 2; ++i) {
            for (const char* uci : fixture.cycle) {
                const auto before = pos;
                Move move{};
                require(parseUCIMove(pos, uci, move), "recorded repetition move is legal");
                UndoState state;
                doMove(pos, move, state);
                recordRealMoveForDrawHistory(before, move, pos);
            }
            require(hasRepetition(pos, 3) == (i == 1), "first occurrence with an unavailable target counts");
        }
        const auto result = searchBestMove(pos, SearchLimits{2, 0, nullptr, nullptr});
        require(result.completed && !result.hasMove && result.score == 0, "threefold draw recorded at the root");
    }
}
void testRoot() {
    for (bool tb : {false, true}) {
        SearchLimits limits{2, 0, nullptr, nullptr}; limits.useSyzygy = tb;
        for (bool checked : {false, true}) for (bool mate : {false, true}) {
            auto p = parseFEN(mate ? "7k/5K2/8/8/8/8/8/7R b - - 100 1"
                                  : checked ? "7k/8/5K2/8/8/8/8/7R b - - 100 1"
                                            : "7k/8/8/8/8/8/8/R1K5 w - - 100 1");
            setup(p, tb);
            auto result = searchBestMove(p, limits);
            require(result.completed && !result.hasMove && !result.bestMoveHasEval && result.depth == 0 &&
                    result.nodes == 0 && result.pvLength == 0 && result.rootMoveResults.empty(), "terminal root result");
            require(mate ? result.score == -SEARCH_MATE_SCORE : result.score == 0, "root mate precedence");
            require(initCalls == 0 && evalCalls == 0 && probeCalls == 0 && eligibilityCalls == 0, "root terminal before NNUE init/TB");
        }
        auto p = parseFEN("7k/8/8/8/8/8/8/R1K5 w - - 10 1");
        setup(p, tb); repeatCurrent(p, 3);
        auto result = searchBestMove(p, limits);
        require(!result.hasMove && result.score == 0 && evalCalls == 0 && initCalls == 0, "root threefold exit");
        setup(p, tb); repeatCurrent(p, 2);
        result = searchBestMove(p, limits);
        require(result.hasMove && result.depth > 0 && initCalls > 0, "second root occurrence remains searchable");
    }
}
void testHashResize() {
    auto pos = parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 8 5");
    setup(pos);
    repeatCurrent(pos, 3);
    const auto history = getDrawHistoryState();
    std::string error;
    require(activeSearch->ttEntries == 1572864u && activeSearch->ttMask == 0,
            "default hash capacity and index mode");
    require(&ttEntry(TT_SIZE - 1) == &activeSearch->tt.back() &&
            &ttEntry(TT_SIZE) == &activeSearch->tt.front(),
            "default index reaches the final slot and wraps");
    const uint64_t key = pos.state.hashKey;
    storeTT(key, 5, 1, 123, TT_EXACT, Move{});
    require(!setSearchHashSize(0, error) && ttEntry(key).key == key,
            "invalid resize retains a warm table");
    require(setSearchHashSize(64, error) &&
            activeSearch->tt.size() == 64 * MIB_BYTES / sizeof(TTEntry) &&
            activeSearch->ttMask == activeSearch->ttEntries - 1 &&
            ttEntry(key).key != key,
            "64 MiB hash selects the expected index mode and clears old entries");
    const auto after = getDrawHistoryState();
    require(after.lastReal == history.lastReal && after.lastValid == history.lastValid &&
            after.lastIrreversible == history.lastIrreversible && hasRepetition(pos, 3),
            "hash resize retains repetition history");
    clearSearchCaches();
    searchBestMove(pos, SearchLimits{2, 0, nullptr, nullptr});
    require(activeSearch->tt.size() == 64 * MIB_BYTES / sizeof(TTEntry),
            "clearing search caches retains configured hash capacity");
    require(setSearchHashSize(DEFAULT_HASH_MIB, error), "restore default hash size");
}

void testTTBounds() {
    auto pos = parseFEN("7k/8/8/8/8/8/8/R1K5 w - - 0 1");
    setup(pos);
    constexpr uint64_t key = 42;
    Move move{}, hint{};
    require(parseUCIMove(pos, "a1a2", move), "TT move fixture");
    int score = 0;
    bool hit = false;
    TTProbeStats stats;
    require(!probeTT(key, 1, 0, -INF_SCORE, INF_SCORE, hint, score, hit, stats) &&
            !hit && stats.probes == 1 && stats.hits == 0, "empty TT probe counts as a miss");
    const int mate = SEARCH_MATE_SCORE - 8;
    storeTT(key, MAX_SEARCH_DEPTH, 3, mate, TT_EXACT, move);
    require(probeTT(key, MAX_SEARCH_DEPTH, 5, -INF_SCORE, INF_SCORE, hint, score, hit, stats) &&
            hit && score == mate - 2 && hint.bits == move.bits, "TT preserves exact mate score, depth and move");
    storeTT(key, 7, 3, -mate, TT_EXACT, move);
    require(probeTT(key, 7, 5, -INF_SCORE, INF_SCORE, hint, score, hit, stats) &&
            hit && score == -mate + 2, "TT preserves negative mate distance");
    storeTT(key, 7, 0, 40, TT_LOWER, move);
    require(probeTT(key, 7, 0, 0, 40, hint, score, hit, stats) && score == 40 &&
            !probeTT(key, 7, 0, 0, 41, hint, score, hit, stats) && hit &&
            !probeTT(key, 8, 0, 0, 40, hint, score, hit, stats) && hit,
            "TT lower bound requires sufficient depth and beta coverage");
    storeTT(key, 7, 0, -40, TT_UPPER, move);
    require(probeTT(key, 7, 0, -40, 0, hint, score, hit, stats) && score == -40 &&
            !probeTT(key, 7, 0, -41, 0, hint, score, hit, stats) && hit,
            "TT upper bound requires alpha coverage");
    require(stats.probes == 8 && stats.hits == 7, "matching entries count even without a cutoff");

    SearchLeaf leaf;
    SearchStats searchStats;
    storeTT(searchTTKey(pos), 3, 1, 123, TT_EXACT, move);
    require(enter(pos, 2, leaf, searchStats) == 123 &&
            searchStats.tt.probes == 1 && searchStats.tt.hits == 1 && searchStats.qsTt.probes == 0,
            "positive-depth score hit counts only in alpha-beta");
}

void testTTAging() {
    SearchContext::Impl game;
    SearchBinding binding(&game);
    const auto start = parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
    auto pos = start;
    setup(pos);
    const auto play = [&](const char* uci) {
        const auto before = pos;
        Move move{};
        require(parseUCIMove(pos, uci, move), "TT aging move fixture");
        UndoState state;
        doMove(pos, move, state);
        recordRealMoveForDrawHistory(before, move, pos);
    };
    const SearchLimits limits{2, 0, nullptr, nullptr};
    searchBestMove(pos, limits);
    play("g1f3");
    play("g8f6");
    searchBestMove(pos, limits);
    require(game.ttGeneration == 0, "root searches and reversible moves leave the generation alone");

    play("e2e4");
    play("b8c6");
    searchBestMove(pos, limits);
    require(game.ttGeneration == 1, "an irreversible move ages the TT even after a quiet reply");
    searchBestMove(pos, limits);
    require(game.ttGeneration == 1, "repeated search does not re-age the TT");

    pos = start;
    resetDrawHistory(pos);
    for (const char* move : {"g1f3", "g8f6", "e2e4", "b8c6", "b1c3"}) play(move);
    searchBestMove(pos, limits);
    require(game.ttGeneration == 1, "replaying UCI move history with another quiet move preserves the generation");

    SearchContext::Impl other;
    {
        SearchBinding otherBinding(&other);
        searchBestMove(pos, limits);
        require(other.ttGeneration == 0, "a separate context starts with no known irreversible moves");
    }

    pos = parseFEN("4k3/p7/8/8/8/8/8/R3K3 w - - 7 1");
    resetDrawHistory(pos);
    play("a1a7");
    searchBestMove(pos, limits);
    require(game.ttGeneration == 2, "capture by a non-pawn ages the TT");

    pos = parseFEN("4k3/8/8/8/8/8/8/4K2R w K - 7 1");
    resetDrawHistory(pos);
    play("h1h2");
    searchBestMove(pos, limits);
    require(pos.state.halfMove == 8 && game.ttGeneration == 3,
            "quiet rook move that loses castling rights ages the TT");

    pos = parseFEN("4k3/8/8/8/8/8/8/4K1R1 w - - 0 1");
    searchBestMove(pos, limits);
    require(game.ttGeneration == 3, "historyless FEN does not imply an irreversible move");
}

void testTTIsolationAndWrap() {
    SearchContext::Impl game;
    SearchBinding binding(&game);
    auto pos = parseFEN("7k/8/8/8/8/8/8/R1K5 w - - 0 1");
    setup(pos);
    constexpr uint64_t ordinaryKey = 42, isolatedKey = 43;
    Move hint{};
    int score = 0;
    bool hit = false;
    TTProbeStats stats;
    const auto probe = [&](uint64_t key) {
        return probeTT(key, 4, 0, -INF_SCORE, INF_SCORE, hint, score, hit, stats);
    };
    storeTT(ordinaryKey, 4, 0, 100, TT_EXACT, Move{});
    game.isolateTranspositionTable = true;
    beginTTSearch();
    require(!probe(ordinaryKey) && !hit, "isolated search rejects a warm ordinary entry");
    storeTT(isolatedKey, 4, 0, 101, TT_EXACT, Move{});
    require(probe(isolatedKey) && score == 101, "isolated entry is usable within its invocation");
    beginTTSearch();
    require(!probe(isolatedKey) && !hit && stats.probes == 3 && stats.hits == 1,
            "rejected generations count as misses");

    game.isolatedTtGeneration = TT_GENERATION_MASK;
    beginTTSearch();
    require(game.isolatedTtGeneration == 0 && ttEntry(isolatedKey).flag == TT_NONE,
            "isolated wrap removes entries from an older cycle");
    storeTT(isolatedKey, 4, 0, 102, TT_EXACT, Move{});
    game.isolateTranspositionTable = false;
    require(game.ttGeneration == 0 && probe(ordinaryKey) && score == 100 &&
            !probe(isolatedKey) && !hit, "ordinary search keeps its generation and rejects isolated entries");

    game.ttGeneration = TT_GENERATION_MASK - 1;
    appendDrawHistory(pos.state.hashKey ^ 1, true, true);
    beginTTSearch();
    require(game.ttGeneration == TT_GENERATION_MASK && probe(ordinaryKey),
            "ordinary search can reuse older ordinary entries");
    const uint64_t collidingKey = ordinaryKey + game.ttEntries;
    storeTT(collidingKey, 3, 0, 103, TT_EXACT, Move{});
    require(ttEntry(ordinaryKey).key == collidingKey, "shallower entry replaces a stale collision");
    if constexpr (!CHILO_TT_ALWAYS_OVERWRITE) {
        storeTT(ordinaryKey, 2, 0, 104, TT_EXACT, Move{});
        require(ttEntry(ordinaryKey).key == collidingKey, "deeper current entry survives a collision");
    }

    appendDrawHistory(pos.state.hashKey ^ 2, true, true);
    beginTTSearch();
    require(game.ttGeneration == 0 && ttEntry(ordinaryKey).flag == TT_NONE &&
            ttEntry(isolatedKey).flag == TT_EXACT, "ordinary wrap clears only ordinary entries");
}

void testDtzRootContracts() {
    const char* tables = std::getenv("CHILO_SYZYGY_PATH");
    if (!tables) return;
    std::string error;
    require(configureSyzygy({tables, 4}, error), "load DTZ root fixture tables");
    auto pos = parseFEN("8/8/8/8/4k3/R7/6K1/3q4 b - - 26 81");
    const auto fen = positionToFEN(pos);
    setup(pos);
    const auto legacyKey = searchTTKey(pos);
    SearchLimits limits{2, 0, nullptr, nullptr};
    limits.parameters = activeSearch->searchParameters; // Match the unsalted keys from setup().
    limits.useSyzygy = true;
    auto result = searchBestMove(pos, limits);
    require(result.syzygyRoot.status == SyzygyRootStatus::Ranked &&
            result.syzygyRoot.admittedMoves < result.syzygyRoot.allowedMoves &&
            result.stats.tbProbes == 0 && searchTTKey(pos) == legacyKey,
            "DTZ filters the root with ordinary NNUE search and TT keys");
    const auto& entry = ttEntry(legacyKey);
    require(entry.key != legacyKey || entry.flag != TT_EXACT,
            "DTZ-filtered root must not publish an unrestricted score");
    const auto before = getDrawHistoryState();
    limits.nodeLimit = 1;
    result = searchBestMove(pos, limits);
    bool admitted = false;
    for (const auto& row : result.syzygyRoot.moves)
        admitted |= row.admitted && movesEqual(row.move, result.bestMove);
    const auto after = getDrawHistoryState();
    require(admitted && result.depth == 0 && !result.completed && positionToFEN(pos) == fen &&
            before.lastReal == after.lastReal && before.lastValid == after.lastValid &&
            before.lastIrreversible == after.lastIrreversible,
            "warm one-node DTZ search must use an admitted fallback and restore history");

    limits.nodeLimit = 0;
    limits.restrictRootMove = true;
    for (const auto& row : result.syzygyRoot.moves)
        if (moveToUCI(row.move) == "d1e2") limits.rootMove = row.move;
    require(isValidMove(limits.rootMove), "locate restricted queen move");
    result = searchBestMove(pos, limits);
    require(result.syzygyRoot.admittedMoves == 1 && movesEqual(result.bestMove, limits.rootMove),
            "DTZ ranking must honor a restricted root");
    require(entry.key != legacyKey || entry.flag != TT_EXACT,
            "restricted DTZ search must not publish an unrestricted score");

    limits.restrictRootMove = false;
    limits.collectRootMoveScores = true;
    result = searchBestMove(pos, limits);
    require(result.syzygyRoot.status == SyzygyRootStatus::Analysis && result.stats.tbProbes == 0 &&
            result.rootMoveResults.size() == static_cast<unsigned>(result.syzygyRoot.legalMoves),
            "all-root analysis must preserve full ordinary scores");
    limits.collectRootMoveScores = false;
    limits.collectBestMoveLeaf = true;
    result = searchBestMove(pos, limits);
    require(result.syzygyRoot.status == SyzygyRootStatus::Analysis && result.stats.tbProbes == 0,
            "root leaf collection must use ordinary NNUE");
    require(configureSyzygy({}, error), "reset DTZ fixture tables");
}

void testDtzTransitionWdl() {
    const char* tables = std::getenv("CHILO_SYZYGY_PATH");
    if (!tables) return;
    std::string error;
    require(configureSyzygy({tables, 4}, error), "load transition WDL fixture tables");
    auto covered = parseFEN("8/8/8/8/4k3/R7/6K1/3q4 b - - 26 81");
    auto transition = parseFEN("8/8/6p1/5P1p/8/4K2k/8/8 b - - 0 64");
    setup(covered);
    SearchLimits limits{2, 0, nullptr, nullptr};
    limits.parameters = activeSearch->searchParameters; // Match the unsalted keys from setup().
    limits.useSyzygy = true;
    const auto ranked = searchBestMove(covered, limits);
    require(ranked.syzygyRoot.status == SyzygyRootStatus::Ranked &&
            ranked.syzygyRoot.interiorMode == SyzygyInteriorMode::Nnue &&
            ranked.syzygyRoot.admittedMoves < ranked.syzygyRoot.allowedMoves &&
            ranked.stats.tbProbes == 0 && searchTTKey(covered) == covered.state.hashKey,
            "ranked DTZ roots use ordinary NNUE and keys");

    const uint64_t marker = covered.state.hashKey ^ 0x73a6cf01ULL;
    storeTT(marker, 5, 1, 123, TT_EXACT, Move{});
    const auto fallback = searchBestMove(transition, limits);
    require(fallback.syzygyRoot.status == SyzygyRootStatus::Unavailable &&
            fallback.syzygyRoot.interiorMode == SyzygyInteriorMode::LegacyWdl &&
            fallback.stats.tbCutoffs != 0 && searchTTKey(transition) == transition.state.hashKey,
            "unranked DTZ root cuts with WDL and uses ordinary keys");
    require(ttEntry(marker).key == marker, "WDL fallback retains warm NNUE entries");

    auto laterClock = transition;
    ++laterClock.state.halfMove;
    activeSearch->nullDepth = 1;
    require(searchTTKey(laterClock) == transition.state.hashKey,
            "WDL fallback shares the ordinary key across clocks and null subtrees");
    activeSearch->nullDepth = 0;

    storeTT(marker, 5, 1, SEARCH_TB_SCORE, TT_LOWER, Move{});
    searchBestMove(covered, limits);
    Move ttMove;
    int ttScore = 0;
    bool ttHit = false;
    TTProbeStats ttStats;
    require(probeTT(marker, 5, 1, 0, SEARCH_TB_SCORE, ttMove, ttScore, ttHit, ttStats) &&
            ttScore == SEARCH_TB_SCORE, "ranked root can reuse warm WDL bounds");

    clearSearchCaches();
    Move moves[MAX_MOVES];
    const int count = genLegalMoves(transition, moves);
    require(count > 1, "transition fixture has multiple moves");
    limits.restrictRootMove = true;
    limits.rootMove = moves[0];
    const auto restricted = searchBestMove(transition, limits);
    const auto key = searchTTKey(transition);
    require(movesEqual(restricted.bestMove, moves[0]) &&
            restricted.syzygyRoot.admittedMoves == 1 &&
            (ttEntry(key).key != key || ttEntry(key).flag != TT_EXACT),
            "unranked restricted search avoids unrestricted exact TT score");
    limits.restrictRootMove = false;
    limits.collectRootMoveScores = true;
    const auto analysis = searchBestMove(transition, limits);
    require(analysis.syzygyRoot.status == SyzygyRootStatus::Analysis &&
            analysis.syzygyRoot.interiorMode == SyzygyInteriorMode::Nnue &&
            analysis.stats.tbProbes == 0 && analysis.rootMoveResults.size() == static_cast<unsigned>(count),
            "transition policy keeps all-move analysis on ordinary NNUE");
    limits.collectRootMoveScores = false;
    limits.useSyzygy = false;
    const auto disabled = searchBestMove(transition, limits);
    require(disabled.stats.tbProbes == 0 && disabled.syzygyRoot.interiorMode == SyzygyInteriorMode::Nnue,
            "disabled tables must not activate legacy WDL");
    require(configureSyzygy({}, error), "reset transition WDL fixture tables");
}

}

void countedDoMove(Position& pos, const Move& move, UndoState& state) {
    if (observeCheckedQs && pos.state.hashKey == checkedQsKey) checkedQsMoves.push_back(move.bits);
    doMove(pos, move, state);
}
int countedEvaluate(const Position& pos) { ++evalCalls; inspectEvalHistory(pos); return evaluate(pos); }
int countedAccumulatorEvaluate(const Position& pos, const NnueAccumulator& acc) {
    ++evalCalls; inspectEvalHistory(pos); return evaluateWithAccumulator(pos, acc);
}
void countedInitAccumulator(const Position& pos, NnueAccumulator& acc) { ++initCalls; initNnueAccumulator(pos, acc); }
bool countedSyzygyEligible(const Position& pos) { ++eligibilityCalls; return forceEligible || syzygyEligible(pos); }
SyzygyWdl countedSyzygyProbe(const Position& pos) {
    if (observeCheckedQs && pos.state.hashKey == checkedQsKey) ++checkedQsTbCalls;
    ++probeCalls;
    return SyzygyWdl::Win;
}

int main() {
    try {
        testDrawBeforeWork();
        testHorizonTt();
        testMateAndEscapableCheck();
        testQuiescenceHistory();
        testNullSubtrees();
        testEnPassantHash();
        testThreefoldAfterDoublePush();
        testRoot();
        testHashResize();
        testTTBounds();
        testTTAging();
        testTTIsolationAndWrap();
        testDtzRootContracts();
        testDtzTransitionWdl();
        testSeeShortcutBoundaries();
        testSeePruningPredicate();
        testQuiescenceStalemate();
        testCheckedQuiescenceEvasions();
        testSearchRepetitionScope();
        testFrontierChecks();
        testCheckExtensions();
        testSeeGatedCheckExtensions();
        std::cout << "Search entry ordering/history tests passed\n";
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
