// Compile search in this test translation unit to exercise entry paths directly
// and count external work without adding instrumentation to production APIs.
#include "engine.h"
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <string>

int countedEvaluate(const Position&);
int countedAccumulatorEvaluate(const Position&, const NnueAccumulator&);
void countedInitAccumulator(const Position&, NnueAccumulator&);
bool countedSyzygyEligible(const Position&);
SyzygyWdl countedSyzygyProbe(const Position&);
#define evaluate countedEvaluate
#define evaluateWithAccumulator countedAccumulatorEvaluate
#define initNnueAccumulator countedInitAccumulator
#define syzygyEligible countedSyzygyEligible
#define probeSyzygyWdl countedSyzygyProbe
#include "search.cpp"
#undef evaluate
#undef evaluateWithAccumulator
#undef initNnueAccumulator
#undef syzygyEligible
#undef probeSyzygyWdl

namespace {
int evalCalls = 0, initCalls = 0, eligibilityCalls = 0, probeCalls = 0;
bool forceEligible = false, inspectHistory = false, stopOnEval = false;
int resetEvaluations = 0;
void require(bool ok, const char* why) { if (!ok) throw std::runtime_error(why); }
void inspectEvalHistory(const Position& pos) {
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
    activeSearch->tt.resize(TT_SIZE);
    activeSearch->stopRequested.store(false);
    activeSearch->nodesSearched = activeSearch->nodeLimit = 0;
    activeSearch->useDeadline = false;
    activeSearch->useSyzygy = tb;
    activeSearch->nullDepth = 0;
    activeSearch->searchParameters = SearchParameters{};
    activeSearch->isolateTranspositionTable = false;
    forceEligible = tb;
    inspectHistory = stopOnEval = false;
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
int enter(Position& p, int depth, SearchLeaf& leaf, SearchStats& stats, int beta = INF_SCORE) {
    SearchNnueState state;
    initSearchNnueState(p, state);
    counters();
    uint64_t nodes = 0;
    Move pv[MAX_SEARCH_DEPTH + 1][MAX_SEARCH_DEPTH];
    int lengths[MAX_SEARCH_DEPTH + 1] = {};
    if (depth < 0) return quiescence(p, state, 1, 0, -INF_SCORE, beta, nodes, stats, &leaf);
    return alphaBeta(p, state, depth, 1, 0, -INF_SCORE, beta, false, false,
                     activeSearch->nullDepth == 0, nodes, stats, pv, lengths, &leaf);
}
void testDrawBeforeWork() {
    for (bool tb : {false, true}) for (bool stopped : {false, true})
    for (bool repetition : {false, true}) for (int depth : {-1, 0, 2}) {
        auto p = parseFEN("7k/8/8/8/8/8/8/R1K5 w - - 0 1");
        if (!repetition) p.state.halfMove = 100;
        setup(p, tb);
        if (repetition) repeatCurrent(p);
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
void testHorizonTt() {
    auto p = parseFEN("7k/8/8/8/8/8/8/R1K5 w - - 0 1");
    for (bool tb : {false, true}) {
        setup(p, tb);
        storeTT(searchTTKey(p), 10, 1, 1234, TT_EXACT, Move{});
        SearchLeaf leaf; SearchStats stats{};
        require(enter(p, 0, leaf, stats) == (tb ? SEARCH_TB_SCORE : 1234), "horizon TT cutoff retains TB bounds");
        require(evalCalls == 0 && !leaf.valid, "TT horizon has no fabricated evaluation payload");
        require(tb ? probeCalls == 1 : probeCalls == 0, "TB must precede horizon TT cutoff");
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
void testQuiescenceHistory() {
    auto p = parseFEN("7k/8/5K2/8/8/8/8/7R b - - 10 1");
    setup(p);
    Move move{}; require(parseUCIMove(p, "h8g8", move), "quiet evasion fixture");
    auto child = p; UndoState u; doMove(child, move, u);
    activeSearch->drawHistory[0] ^= 1; // The starting checked position itself has not repeated.
    appendDrawHistory(child.state.hashKey, false, true);
    appendDrawHistory(p.state.hashKey, false, true);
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
    // Captures and quiet promotions reset the boundary; no earlier occurrence
    // may cut off their child. Also exercise sibling/evasion history restoration.
    for (bool stopped : {false, true}) for (const char* fen : {"7k/r7/8/8/8/8/8/R1K5 w - - 10 1",
                            "7k/P7/8/8/8/8/8/2K5 w - - 10 1"}) {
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
void testSyzygyRootFilterContracts() {
    const char* tables = std::getenv("CHILO_SYZYGY_PATH");
    if (!tables) return;
    std::string error;
    require(configureSyzygy({tables, 4}, error), "load WDL root fixture tables");
    auto pos = parseFEN("8/8/3R4/k1K5/4b3/8/8/8 w - - 0 71");
    auto fen = positionToFEN(pos);
    setup(pos);
    Move legal[MAX_MOVES];
    const int count = genLegalMoves(pos, legal);
    Move kd4{};
    for (int i = 0; i < count; ++i)
        if (moveToUCI(legal[i]) == "c5d4") kd4 = legal[i];
    require(isValidMove(kd4), "Kd4 must be legal");
    SearchLimits limits{2, 0, nullptr, nullptr};
    limits.useSyzygy = true;
    limits.parameters.syzygyRootFilter = true;
    limits.parameters.syzygySearchPolicy = SyzygySearchPolicy::Legacy;
    auto result = searchBestMove(pos, limits);
    require(result.syzygyRoot.status == SyzygyRootStatus::Ranked &&
            result.syzygyRoot.admittedMoves < count && !movesEqual(result.bestMove, kd4),
            "playing root must reject Kd4");
    const auto& entry = ttEntry(searchTTKey(pos));
    require(entry.key != searchTTKey(pos) || entry.flag != TT_EXACT,
            "filtered root must not store unrestricted exact score");
    const auto before = getDrawHistoryState();
    limits.nodeLimit = 1;
    result = searchBestMove(pos, limits);
    require(result.hasMove && result.depth == 0 && !result.completed &&
            result.syzygyRoot.status == SyzygyRootStatus::Ranked &&
            !movesEqual(result.bestMove, kd4), "warm interrupted root must retain admissible fallback");
    const auto after = getDrawHistoryState();
    require(positionToFEN(pos) == fen && before.lastReal == after.lastReal &&
            before.lastValid == after.lastValid && before.lastIrreversible == after.lastIrreversible,
            "root ranking must restore board and history");

    limits.nodeLimit = 0;
    limits.restrictRootMove = true;
    limits.rootMove = kd4;
    result = searchBestMove(pos, limits);
    require(movesEqual(result.bestMove, kd4) && result.syzygyRoot.legalMoves == count &&
            result.syzygyRoot.allowedMoves == 1 && result.syzygyRoot.admittedMoves == 1,
            "root ranking must honor caller restriction");
    limits.restrictRootMove = false;
    limits.collectRootMoveScores = true;
    limits.parameters.syzygySearchPolicy = SyzygySearchPolicy::TreeNnue;
    result = searchBestMove(pos, limits);
    require(result.syzygyRoot.status == SyzygyRootStatus::Analysis &&
            activeSearch->syzygyPolicy == SyzygySearchPolicy::Legacy && activeSearch->useSyzygy &&
            result.rootMoveResults.size() == static_cast<unsigned>(count),
            "all-root score contract must bypass filtering");
    limits.collectRootMoveScores = false;
    limits.collectBestMoveLeaf = true;
    result = searchBestMove(pos, limits);
    require(result.syzygyRoot.status == SyzygyRootStatus::Analysis &&
            result.syzygyRoot.admittedMoves == count, "leaf collection must bypass filtering");
    require(configureSyzygy({}, error), "reset WDL fixture tables");
}

void testSyzygyTreeFilterContracts() {
    const char* tables = std::getenv("CHILO_SYZYGY_PATH");
    if (!tables) return;
    std::string error;
    require(configureSyzygy({tables, 4}, error), "load WDL tree fixture tables");

    // The defender can draw with Kg2 but loses after Kg3.
    const char* fen = "8/8/7R/5K2/8/7k/8/7q b - - 1 78";
    auto pos = parseFEN(fen);
    for (bool pv : {false, true}) {
        setup(pos);
        activeSearch->syzygyPolicy = SyzygySearchPolicy::TreeNnue;
        SearchNnueState nnue;
        initSearchNnueState(pos, nnue);
        SearchStats stats{};
        SearchLeaf leaf;
        uint64_t nodes = 0;
        Move line[MAX_SEARCH_DEPTH + 1][MAX_SEARCH_DEPTH];
        int lengths[MAX_SEARCH_DEPTH + 1] = {};
        const auto history = getDrawHistoryState();
        alphaBeta(pos, nnue, 1, 1, 0, -INF_SCORE, pv ? INF_SCORE : 0, pv, true,
                  true, nodes, stats, line, lengths, &leaf);
        require(stats.tbRankAttempts == 1 && stats.tbRankComplete == 1 &&
                stats.tbMovesExcluded == 1 && stats.tbCutoffs == 0,
                "PV and scout must filter the same defender replies");
        require(lengths[1] > 0 && moveToUCI(line[1][0]) == "h3g2",
                "retain the draw-preserving defense");
        const auto after = getDrawHistoryState();
        require(positionToFEN(pos) == fen && history.lastValid == after.lastValid &&
                history.lastIrreversible == after.lastIrreversible,
                "interior ranking restores the board and history");
    }

    setup(pos);
    activeSearch->syzygyPolicy = SyzygySearchPolicy::TreeNnue;
    const uint64_t originalKey = searchTTKey(pos);
    storeTT(originalKey, 6, 1, 123, TT_EXACT, Move{});
    Move hint{};
    int score = 0;
    bool hit = false;
    require(probeTT(originalKey, 1, 1, -INF_SCORE, INF_SCORE, hint, score, hit) && score == 123,
            "warm score is reusable for identical reversible history");
    activeSearch->drawHistory[0] ^= 1;
    appendDrawHistory(pos.state.hashKey, false, true);
    require(searchTTKey(pos) != originalKey &&
            !probeTT(searchTTKey(pos), 1, 1, -INF_SCORE, INF_SCORE, hint, score, hit),
            "different reversible history must miss a warm score for the same board");
    const auto treeKey = searchTTKey(pos);
    activeSearch->syzygyPolicy = SyzygySearchPolicy::RootNnue;
    require(searchTTKey(pos) != treeKey, "search policies must have distinct TT keys");

    setup(pos);
    activeSearch->syzygyPolicy = SyzygySearchPolicy::TreeNnue;
    activeSearch->nodeLimit = 1;
    SearchLeaf leaf;
    SearchStats stats{};
    enter(pos, 2, leaf, stats);
    require(activeSearch->stopRequested.load() && positionToFEN(pos) == fen &&
            getDrawHistoryState().lastValid == 0,
            "interrupted tree ranking must restore the board and history");
    auto mate = parseFEN("7k/6Q1/5K2/8/8/8/8/8 b - - 100 1");
    auto stalemate = parseFEN("7k/5Q2/6K1/8/8/8/8/8 b - - 8 34");
    for (auto* terminal : {&mate, &stalemate}) {
        setup(*terminal);
        activeSearch->syzygyPolicy = SyzygySearchPolicy::TreeNnue;
        stats = {};
        const auto terminalScore = enter(*terminal, 2, leaf, stats);
        require((terminal == &mate ? terminalScore < -SEARCH_MATE_THRESHOLD : terminalScore == 0) &&
                stats.tbRankAttempts == 0 && leaf.valid && leaf.terminal,
                "mate at clock 100 and stalemate must resolve before ranking");
    }
    setup(pos);
    activeSearch->syzygyPolicy = SyzygySearchPolicy::TreeNnue;
    repeatCurrent(pos);
    stats = {};
    require(enter(pos, 2, leaf, stats) == 0 && stats.tbRankAttempts == 0,
            "recursive repetition resolves before ranking");
    require(configureSyzygy({}, error), "reset WDL tree fixture tables");
}

void testRootNnueTTPolicy() {
    auto pos = parseFEN("8/8/3R4/k1K5/4b3/8/8/8 w - - 0 71");
    setup(pos);
    activeSearch->syzygyPolicy = SyzygySearchPolicy::Legacy;
    const auto ordinaryKey = searchTTKey(pos);
    storeTT(ordinaryKey, 6, 1, 123, TT_EXACT, Move{});
    activeSearch->syzygyPolicy = SyzygySearchPolicy::RootNnue;
    activeSearch->drawHistory[0] ^= 1;
    appendDrawHistory(pos.state.hashKey, false, true);
    auto laterClock = pos;
    laterClock.state.halfMove = 10;
    Move hint{};
    int score = 0;
    bool hit = false;
    require(searchTTKey(laterClock) == ordinaryKey &&
            probeTT(searchTTKey(laterClock), 1, 1, -INF_SCORE, INF_SCORE, hint, score, hit) &&
            score == 123, "root NNUE uses ordinary reusable position keys");

    activeSearch->searchParameters.rule50EvalDamping = true;
    const auto dampedKey = searchTTKey(laterClock);
    require(dampedKey != searchTTKey(pos), "root NNUE with damping keys the clock");
    activeSearch->syzygyPolicy = SyzygySearchPolicy::Legacy;
    require(searchTTKey(laterClock) == dampedKey, "root NNUE uses ordinary damping keys");

    const char* tables = std::getenv("CHILO_SYZYGY_PATH");
    if (!tables) return;
    std::string error;
    require(configureSyzygy({tables, 4}, error), "load root NNUE tables");
    SearchLimits limits{2, 0, nullptr, nullptr};
    limits.useSyzygy = true;
    limits.parameters.syzygySearchPolicy = SyzygySearchPolicy::RootNnue;
    setup(pos);
    auto result = searchBestMove(pos, limits);
    auto hasExact = [](const Position& root) {
        const auto key = searchTTKey(root);
        const auto& entry = ttEntry(key);
        return entry.key == key && entry.flag == TT_EXACT;
    };
    require(result.syzygyRoot.status == SyzygyRootStatus::Ranked &&
            result.syzygyRoot.admittedMoves < result.syzygyRoot.legalMoves && !hasExact(pos),
            "filtered root NNUE must not publish an unrestricted exact score");

    auto outside = parseFEN("5R2/8/8/8/5pk1/2r5/5K2/8 w - - 10 166");
    setup(outside);
    Move legal[MAX_MOVES];
    require(genLegalMoves(outside, legal) > 1, "uncovered fixture must have multiple moves");
    limits.restrictRootMove = true;
    limits.rootMove = legal[0];
    result = searchBestMove(outside, limits);
    require(result.syzygyRoot.status == SyzygyRootStatus::Unavailable &&
            result.depth == 2 && movesEqual(result.bestMove, legal[0]) && !hasExact(outside),
            "restricted root NNUE must not publish an exact score on ranking fallback");
    limits.restrictRootMove = false;
    result = searchBestMove(outside, limits);
    require(result.depth == 2 && hasExact(outside),
            "root NNUE with its full legal set may publish an exact score");
    require(configureSyzygy({}, error), "reset root NNUE fixture tables");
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
    limits.useSyzygy = true;
    limits.parameters.syzygySearchPolicy = SyzygySearchPolicy::RootDtz;
    auto result = searchBestMove(pos, limits);
    require(result.syzygyRoot.dtz && result.syzygyRoot.status == SyzygyRootStatus::Ranked &&
            result.syzygyRoot.admittedMoves < result.syzygyRoot.allowedMoves &&
            result.stats.tbProbes == 0 && !activeSearch->useSyzygy && searchTTKey(pos) == legacyKey,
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
    limits.useSyzygy = true;
    limits.parameters.syzygySearchPolicy = SyzygySearchPolicy::RootDtzWdl;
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
    require(probeTT(marker, 5, 1, 0, SEARCH_TB_SCORE, ttMove, ttScore, ttHit) &&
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

int countedEvaluate(const Position& pos) { ++evalCalls; inspectEvalHistory(pos); return evaluate(pos); }
int countedAccumulatorEvaluate(const Position& pos, const NnueAccumulator& acc) {
    ++evalCalls; inspectEvalHistory(pos); return evaluateWithAccumulator(pos, acc);
}
void countedInitAccumulator(const Position& pos, NnueAccumulator& acc) { ++initCalls; initNnueAccumulator(pos, acc); }
bool countedSyzygyEligible(const Position& pos) { ++eligibilityCalls; return forceEligible || syzygyEligible(pos); }
SyzygyWdl countedSyzygyProbe(const Position&) { ++probeCalls; return SyzygyWdl::Win; }

int main() {
    try {
        testDrawBeforeWork(); testHorizonTt(); testMateAndEscapableCheck(); testQuiescenceHistory(); testNullSubtrees(); testRoot(); testSyzygyRootFilterContracts(); testSyzygyTreeFilterContracts(); testRootNnueTTPolicy(); testDtzRootContracts(); testDtzTransitionWdl();
        std::cout << "Search entry ordering/history tests passed\n";
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
