#include "engine.h"
#include "search_pruning.h"
#include "search_nmp.h"
#include "search_lmr.h"

#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstdint>
#include <new>
#include <optional>
#include <utility>
#include <vector>

namespace {

constexpr int INF_SCORE = 30000;
constexpr int DELTA_MARGIN = 500;
constexpr int NULL_MOVE_REDUCTION = 3;
constexpr int DEEP_NULL_MOVE_REDUCTION = 4;
constexpr int NNUE_REBUILD_PIECE_THRESHOLD = 5;
#ifndef CHILO_TT_ALWAYS_OVERWRITE
#define CHILO_TT_ALWAYS_OVERWRITE 0
#endif

using TTGeneration = uint16_t;
constexpr TTGeneration TT_ISOLATED_BIT = 0x8000;
constexpr TTGeneration TT_GENERATION_MASK = TT_ISOLATED_BIT - 1;

enum TTFlag : uint8_t { TT_NONE, TT_EXACT, TT_LOWER, TT_UPPER };

enum CutoffMoveType : uint8_t {
    CUTOFF_TT,
    CUTOFF_CAPTURE,
    CUTOFF_KILLER,
    CUTOFF_QUIET,
    CUTOFF_PROMOTION,
    CUTOFF_OTHER,
};

struct TTEntry {
    uint64_t key = 0;
    Move bestMove{};
    int16_t score = 0;
    uint8_t depth = 0;
    uint8_t flag = TT_NONE;
    TTGeneration generation = 0;
};
static_assert(sizeof(TTEntry) == 16);

constexpr std::size_t MIB_BYTES = 1024u * 1024u;
constexpr std::size_t TT_SIZE = DEFAULT_HASH_MIB * MIB_BYTES / sizeof(TTEntry);
constexpr std::size_t ttIndexMask(std::size_t entries) {
    return (entries & (entries - 1)) == 0 ? entries - 1 : 0;
}

using NullMoveState = PositionState;

struct HistoryMoveInfo {
    Piece movingPiece;
    Piece capturedPiece;
    uint8_t castlingBefore;
};

struct SeeState {
    uint64_t pieces[2][PIECE_TYPE_COUNT];
    uint64_t occupancy[2];
    uint64_t occupancyAll;
};

struct SeeMoveInfo {
    Piece capturedPiece;
    Piece movingPiece;
    Piece occupyingPiece;
    int targetSq;
    int gain;
    int occupyingValue;
};

struct SearchLeaf {
    Position pos{};
    int score = 0;
    bool valid = false;
    bool inCheck = false;
    bool terminal = false;
};

struct SearchNnueState {
    std::vector<NnueAccumulator> frames;
};

}  // namespace

struct SearchContext::Impl {
    std::atomic<SearchStopReason> stopReason{SearchStopReason::None};
    std::chrono::steady_clock::time_point deadline;
    bool useDeadline = false;
    uint64_t nodesSearched = 0;
    uint64_t nodeLimit = 0;
    SearchParameters searchParameters{};
    std::unique_ptr<chilo_search_detail::LogQuietDepthReductions> lmrDepthReductions;
    bool isolateTranspositionTable = false;
    bool useSyzygy = false; // Legacy score bounds and cutoffs only.
    bool playingTablebases = false;
    uint64_t tbGeneration = 0;
    int nullDepth = 0;
#ifdef CHILO_FUTILITY_SITE_COLLECT
    int futilitySiteMaxDepth = 0;
    int futilitySiteMinBeta = -SEARCH_MATE_SCORE;
    FutilitySiteCallback futilitySiteCallback = nullptr;
    void* futilitySiteUserData = nullptr;
#endif
    std::vector<TTEntry> tt;
    std::size_t ttEntries = TT_SIZE;
    std::size_t ttMask = ttIndexMask(TT_SIZE);
    TTGeneration ttGeneration = 0;
    TTGeneration isolatedTtGeneration = 0;
    std::optional<uint64_t> lastTtIrreversibleKey;
    Move killers[MAX_SEARCH_DEPTH][2]{};
    int history[2][64][64] = {};
    std::vector<uint64_t> drawHistory = std::vector<uint64_t>(MAX_DRAW_HISTORY);
    int lastIrreversible = 0;
    int lastReal = 0;
    int lastValid = 0;
    bool drawHistoryInitialized = false;

    Impl() {
        // The cached reduction table is empty until this context's first search.
        searchParameters.lmrDepthScaling = {};
    }
};

namespace {
SearchContext::Impl defaultSearch;
thread_local SearchContext::Impl* activeSearch = &defaultSearch;
struct SearchBinding {
    SearchContext::Impl* previous;
    explicit SearchBinding(SearchContext::Impl* context) : previous(activeSearch) { activeSearch = context; }
    ~SearchBinding() { activeSearch = previous; }
};

bool movesEqual(const Move& a, const Move& b) {
    return a.from() == b.from() && a.to() == b.to() && a.promotion() == b.promotion() &&
           a.isEnPassant() == b.isEnPassant() && a.isCastle() == b.isCastle() && a.isDoublePush() == b.isDoublePush();
}

bool isValidMove(const Move& move) {
    return move.from() != move.to() || move.promotion() != EMPTY || move.isEnPassant() || move.isCastle() || move.isDoublePush();
}

void setLeaf(SearchLeaf* leaf, const Position& pos, int score, bool inCheck = false, bool terminal = false) {
    if (leaf == nullptr) return;
    leaf->pos = pos;
    leaf->score = terminal ? score : evaluate(pos);
    leaf->valid = true;
    leaf->inCheck = inCheck;
    leaf->terminal = terminal;
}

void clearBestMoveEval(SearchResult& result) {
    result.bestMoveEvalScore = 0;
    result.bestMoveEvalPieceCount = 0;
    result.bestMoveEvalSideToMove = WHITE;
    result.bestMoveHasEval = false;
    result.bestMoveEvalInCheck = false;
    result.bestMoveEvalIsTerminal = false;
    result.bestMoveEvalFen.clear();
}

void setBestMoveEval(SearchResult& result, const SearchLeaf& leaf) {
    if (!leaf.valid) {
        clearBestMoveEval(result);
        return;
    }
    result.bestMoveEvalScore = leaf.score;
    result.bestMoveEvalPieceCount = __builtin_popcountll(leaf.pos.occupancyAll);
    result.bestMoveEvalSideToMove = leaf.pos.state.sideToMove;
    result.bestMoveHasEval = true;
    result.bestMoveEvalInCheck = leaf.inCheck;
    result.bestMoveEvalIsTerminal = leaf.terminal;
    result.bestMoveEvalFen = positionToFEN(leaf.pos);
}

Color opposite(Color side) {
    return side == WHITE ? BLACK : WHITE;
}

#ifndef CHILO_PIECE_VALUE_PROFILE
#define CHILO_PIECE_VALUE_PROFILE 2
#endif

constexpr int PIECE_VALUES[][7] = {
    {0, 100, 330, 330, 500, 900, 0},
    {0, 185, 735, 784, 1010, 1497, 0},
    {0, 185, 760, 760, 1010, 1497, 0},
};
static_assert(CHILO_PIECE_VALUE_PROFILE >= 0 && CHILO_PIECE_VALUE_PROFILE < 3,
              "unknown piece value profile");

int moveValueGuess(Piece piece) {
    return PIECE_VALUES[CHILO_PIECE_VALUE_PROFILE][pt(piece)];
}

Piece capturedPieceForMove(const Position& pos, const Move& move) {
    if (move.isEnPassant()) return pos.state.sideToMove == WHITE ? B_PAWN : W_PAWN;
    return pieceAt(pos, move.to());
}

bool isCaptureMove(const Position& pos, const Move& move) {
    return capturedPieceForMove(pos, move) != EMPTY;
}

bool isTacticalMove(const Position& pos, const Move& move) {
    return isCaptureMove(pos, move) || move.promotion() != EMPTY;
}

bool isQuietMove(const Position& pos, const Move& move) {
    return !isTacticalMove(pos, move) && !move.isCastle();
}

int deltaCaptureGain(Piece captured) {
    // Capture gains estimated on the g4t4 score scale.
    constexpr int gains[] = {0, 126, 430, 430, 640, 1270, 0};
    return gains[pt(captured)];
}

int promotionGain(const Move& move) {
    if (move.promotion() == EMPTY) return 0;
    return moveValueGuess(move.promotion()) - moveValueGuess(W_PAWN);
}

Piece pieceFor(Color side, int type) {
    static constexpr Piece whitePieces[PIECE_TYPE_COUNT] = {
        W_PAWN, W_KNIGHT, W_BISHOP, W_ROOK, W_QUEEN, W_KING
    };
    static constexpr Piece blackPieces[PIECE_TYPE_COUNT] = {
        B_PAWN, B_KNIGHT, B_BISHOP, B_ROOK, B_QUEEN, B_KING
    };
    return side == WHITE ? whitePieces[type] : blackPieces[type];
}

bool promotionSquare(Color side, int sq) {
    return side == WHITE ? R(sq) == 7 : R(sq) == 0;
}

void initSeeState(const Position& pos, SeeState& state) {
    for (int color = 0; color < 2; color++) {
        state.occupancy[color] = pos.occupancy[color];
        for (int type = 0; type < PIECE_TYPE_COUNT; type++) {
            state.pieces[color][type] = pos.pieceBitboards[color][type];
        }
    }
    state.occupancyAll = pos.occupancyAll;
}

void removeSeePiece(SeeState& state, Color side, Piece piece, int sq) {
    int type = pieceTypeIndex(piece);
    uint64_t bit = bitAt(sq);
    state.pieces[side][type] &= ~bit;
    state.occupancy[side] &= ~bit;
    state.occupancyAll &= ~bit;
}

void addSeePiece(SeeState& state, Color side, Piece piece, int sq) {
    int type = pieceTypeIndex(piece);
    uint64_t bit = bitAt(sq);
    state.pieces[side][type] |= bit;
    state.occupancy[side] |= bit;
    state.occupancyAll |= bit;
}

uint64_t attackersToSquare(const SeeState& state, int sq, Color side) {
    const AttackTables& tables = attackTables();
    uint64_t attackers = 0;
    attackers |= state.pieces[side][pieceTypeIndex(pieceFor(side, 0))] & tables.pawnAttackers[side][sq];
    attackers |= state.pieces[side][pieceTypeIndex(pieceFor(side, 1))] & tables.knight[sq];
    attackers |= state.pieces[side][pieceTypeIndex(pieceFor(side, 5))] & tables.king[sq];

    uint64_t bishops = state.pieces[side][pieceTypeIndex(pieceFor(side, 2))];
    uint64_t rooks = state.pieces[side][pieceTypeIndex(pieceFor(side, 3))];
    uint64_t queens = state.pieces[side][pieceTypeIndex(pieceFor(side, 4))];
    attackers |= bishopAttacks(sq, state.occupancyAll) & (bishops | queens);
    attackers |= rookAttacks(sq, state.occupancyAll) & (rooks | queens);
    return attackers;
}

bool pickLeastValuableAttacker(const SeeState& state, Color side, uint64_t attackers, int& fromSq, Piece& piece) {
    for (int type = 0; type < PIECE_TYPE_COUNT; type++) {
        uint64_t candidates = attackers & state.pieces[side][type];
        if (candidates == 0) continue;
        fromSq = __builtin_ctzll(candidates);
        piece = pieceFor(side, type);
        return true;
    }
    return false;
}

int seeGain(SeeState& state, int sq, Color side, Piece targetPiece) {
    uint64_t attackers = attackersToSquare(state, sq, side);
    while (attackers) {
        int fromSq = -1;
        Piece attacker = EMPTY;
        if (!pickLeastValuableAttacker(state, side, attackers, fromSq, attacker)) break;

        Color defendingSide = opposite(side);
        Piece occupant = attacker;
        int immediateGain = moveValueGuess(targetPiece);
        if (pt(attacker) == 1 && promotionSquare(side, sq)) {
            occupant = side == WHITE ? W_QUEEN : B_QUEEN;
            immediateGain += moveValueGuess(occupant) - moveValueGuess(attacker);
        }

        removeSeePiece(state, defendingSide, targetPiece, sq);
        removeSeePiece(state, side, attacker, fromSq);
        addSeePiece(state, side, occupant, sq);

        const auto king = state.pieces[side][pieceTypeIndex(pieceFor(side, 5))];
        const bool legalCapture = king != 0 && attackersToSquare(state, __builtin_ctzll(king), defendingSide) == 0;

        int gain = 0;
        if (legalCapture) gain = std::max(0, immediateGain - seeGain(state, sq, defendingSide, occupant));

        removeSeePiece(state, side, occupant, sq);
        addSeePiece(state, side, attacker, fromSq);
        addSeePiece(state, defendingSide, targetPiece, sq);

        if (legalCapture) return gain;
        attackers &= ~bitAt(fromSq);
    }
    return 0;
}

SeeMoveInfo makeSeeMoveInfo(const Position& pos, const Move& move) {
    Piece movingPiece = pieceAt(pos, move.from());
    Piece occupyingPiece = move.promotion() != EMPTY ? move.promotion() : movingPiece;
    Piece capturedPiece = capturedPieceForMove(pos, move);
    return {
        capturedPiece,
        movingPiece,
        occupyingPiece,
        move.to(),
        moveValueGuess(capturedPiece) + promotionGain(move),
        moveValueGuess(occupyingPiece),
    };
}

int staticExchangeEvalExact(const Position& pos, const Move& move, const SeeMoveInfo& info) {
    if (info.capturedPiece == EMPTY) return move.promotion() != EMPTY ? promotionGain(move) : 0;

    SeeState state{};
    initSeeState(pos, state);

    Color us = pos.state.sideToMove;
    Color them = opposite(us);

    removeSeePiece(state, us, info.movingPiece, move.from());
    if (move.isEnPassant()) {
        int capSq = (us == WHITE ? R(move.to()) - 1 : R(move.to()) + 1) * 8 + F(move.to());
        removeSeePiece(state, them, info.capturedPiece, capSq);
    } else {
        removeSeePiece(state, them, info.capturedPiece, info.targetSq);
    }
    addSeePiece(state, us, info.occupyingPiece, info.targetSq);

    return info.gain - seeGain(state, info.targetSq, them, info.occupyingPiece);
}

bool staticExchangeEvalIsNonNegative(const Position& pos, const Move& move) {
    SeeMoveInfo info = makeSeeMoveInfo(pos, move);
    Color recapturingSide = opposite(pos.state.sideToMove);
    Piece recapturingPawn = recapturingSide == WHITE ? W_PAWN : B_PAWN;
    bool pawnRecaptureCanPromote =
        promotionSquare(recapturingSide, info.targetSq) &&
        (pos.pieceBitboards[recapturingSide][pieceTypeIndex(recapturingPawn)] &
         attackTables().pawnAttackers[recapturingSide][info.targetSq]) != 0;

    if (info.capturedPiece != EMPTY && info.gain >= info.occupyingValue && !pawnRecaptureCanPromote) {
#if defined(CHESS_VALIDATE_STATE)
        int exactSee = staticExchangeEvalExact(pos, move, info);
        if (exactSee < 0) {
            std::fprintf(stderr,
                         "SEE fast-path mismatch: fen=\"%s\" move=%s gain=%d occupying_value=%d exact_see=%d\n",
                         positionToFEN(pos).c_str(),
                         moveToUCI(move).c_str(),
                         info.gain,
                         info.occupyingValue,
                         exactSee);
        }
        assert(exactSee >= 0);
#endif
        return true;
    }
    return staticExchangeEvalExact(pos, move, info) >= 0;
}

int captureOrderScore(const Position& pos, const Move& move) {
    Piece movingPiece = pieceAt(pos, move.from());
    Piece capturedPiece = capturedPieceForMove(pos, move);
    return 10 * moveValueGuess(capturedPiece) - moveValueGuess(movingPiece) + promotionGain(move);
}

void recordSearchStop(std::atomic<SearchStopReason>& stopReason, SearchStopReason reason) {
    SearchStopReason expected = SearchStopReason::None;
    stopReason.compare_exchange_strong(expected, reason, std::memory_order_relaxed);
}

bool shouldStop() {
    auto& stopReason = activeSearch->stopReason;
    if (stopReason.load(std::memory_order_relaxed) != SearchStopReason::None) return true;
    if (activeSearch->nodeLimit > 0 && activeSearch->nodesSearched >= activeSearch->nodeLimit) {
        recordSearchStop(stopReason, SearchStopReason::NodeLimit);
        return true;
    }
    if (activeSearch->useDeadline && std::chrono::steady_clock::now() >= activeSearch->deadline) {
        recordSearchStop(stopReason, SearchStopReason::Deadline);
        return true;
    }
    return false;
}

void countNode(uint64_t& iterationNodes) {
    iterationNodes++;
    if (activeSearch->nodeLimit > 0) activeSearch->nodesSearched++;
}

bool hasNonPawnMaterial(const Position& pos, Color side) {
    return pos.pieceBitboards[side][pieceTypeIndex(side == WHITE ? W_KNIGHT : B_KNIGHT)] != 0 ||
           pos.pieceBitboards[side][pieceTypeIndex(side == WHITE ? W_BISHOP : B_BISHOP)] != 0 ||
           pos.pieceBitboards[side][pieceTypeIndex(side == WHITE ? W_ROOK : B_ROOK)] != 0 ||
           pos.pieceBitboards[side][pieceTypeIndex(side == WHITE ? W_QUEEN : B_QUEEN)] != 0;
}

HistoryMoveInfo historyMoveInfo(const Position& pos, const Move& move) {
    return {pieceAt(pos, move.from()), capturedPieceForMove(pos, move), packCastling(pos)};
}

bool moveIsIrreversible(const HistoryMoveInfo& info, uint8_t castlingAfter) {
    return pt(info.movingPiece) == 1 || info.capturedPiece != EMPTY || info.castlingBefore != castlingAfter;
}

void appendDrawHistory(uint64_t hashKey, bool irreversible, bool realMove) {
    if (size_t(activeSearch->lastValid + 1) >= activeSearch->drawHistory.size()) {
        activeSearch->drawHistory.resize(activeSearch->drawHistory.size() * 2);
    }
    activeSearch->lastValid++;
    activeSearch->drawHistory[activeSearch->lastValid] = hashKey;
    if (realMove) activeSearch->lastReal = activeSearch->lastValid;
    if (irreversible) activeSearch->lastIrreversible = activeSearch->lastValid;
    activeSearch->drawHistoryInitialized = true;
}

void pushSearchHistory(uint64_t hashKey, bool irreversible, int& savedLastValid, int& savedLastIrreversible) {
    savedLastValid = activeSearch->lastValid;
    savedLastIrreversible = activeSearch->lastIrreversible;
    appendDrawHistory(hashKey, irreversible, false);
}

void popSearchHistory(int savedLastValid, int savedLastIrreversible) {
    activeSearch->lastValid = savedLastValid;
    activeSearch->lastIrreversible = savedLastIrreversible;
}

void doNullMove(Position& pos, NullMoveState& state) {
    state = pos.state;

    pos.state.hashKey ^= enPassantHash(pos);
    pos.state.enPassant = -1;
    pos.state.sideToMove = pos.state.sideToMove == WHITE ? BLACK : WHITE;
    pos.state.halfMove++;
    if (pos.state.sideToMove == WHITE) pos.state.fullMove++;
    pos.state.hashKey ^= sideToMoveHash();
#ifdef CHESS_VALIDATE_STATE
    assert(representationConsistent(pos));
#endif
}

void undoNullMove(Position& pos, const NullMoveState& state) {
    pos.state = state;
#ifdef CHESS_VALIDATE_STATE
    assert(representationConsistent(pos));
#endif
}

int scoreToTT(int score, int ply) {
    if (score > SEARCH_MATE_THRESHOLD) return score + ply;
    if (score < -SEARCH_MATE_THRESHOLD) return score - ply;
    return score;
}

int scoreFromTT(int score, int ply) {
    if (score > SEARCH_MATE_THRESHOLD) return score - ply;
    if (score < -SEARCH_MATE_THRESHOLD) return score + ply;
    return score;
}

TTGeneration currentTTGeneration() {
    if (activeSearch->isolateTranspositionTable)
        return TT_ISOLATED_BIT | activeSearch->isolatedTtGeneration;
    return activeSearch->ttGeneration;
}

void advanceTTGeneration(TTGeneration& generation, TTGeneration isolationBit) {
    if (generation == TT_GENERATION_MASK) {
        for (TTEntry& entry : activeSearch->tt) {
            if ((entry.generation & TT_ISOLATED_BIT) == isolationBit) entry = TTEntry{};
        }
        generation = 0;
    } else {
        ++generation;
    }
}

void beginTTSearch() {
    if (activeSearch->isolateTranspositionTable) {
        advanceTTGeneration(activeSearch->isolatedTtGeneration, TT_ISOLATED_BIT);
    } else if (activeSearch->lastIrreversible > 0) {
        // UCI replays the whole game on each position command. Compare the
        // position after the latest irreversible move across searches.
        const uint64_t key = activeSearch->drawHistory[activeSearch->lastIrreversible];
        if (activeSearch->lastTtIrreversibleKey != key) {
            advanceTTGeneration(activeSearch->ttGeneration, 0);
            activeSearch->lastTtIrreversibleKey = key;
        }
    }
}

TTEntry& ttEntry(uint64_t key) {
    const std::size_t mask = activeSearch->ttMask;
    return activeSearch->tt[mask ? key & mask : key % activeSearch->ttEntries];
}

uint64_t searchTTKey(const Position& pos) {
    const auto& parameters = activeSearch->searchParameters;
    uint64_t key = pos.state.hashKey;
    if ((activeSearch->useSyzygy && !activeSearch->playingTablebases) || parameters.rule50EvalDamping) {
        uint64_t salt = 0x94d049bb133111ebULL ^ static_cast<uint64_t>(pos.state.halfMove);
        if (activeSearch->nullDepth) salt ^= 0x9e3779b97f4a7c15ULL;
        key ^= splitmix64(salt);
    }
    if (parameters.qsFrontierChecks) key ^= 0x85d6771ff339df37ULL;
    return key;
}

bool probeTT(uint64_t key, int depth, int ply, int alpha, int beta, Move& bestMove, int& score,
             bool& entryHit, TTProbeStats& stats) {
    ++stats.probes;
    entryHit = false;
    const TTEntry& entry = ttEntry(key);
    if (entry.key != key) return false;
    if (activeSearch->isolateTranspositionTable) {
        if (entry.generation != currentTTGeneration()) return false;
    } else if (entry.generation & TT_ISOLATED_BIT) {
        return false;
    }
    entryHit = entry.flag != TT_NONE;
    stats.hits += entryHit;
    if (isValidMove(entry.bestMove)) bestMove = entry.bestMove;
    if (entry.depth < depth) return false;

    score = scoreFromTT(entry.score, ply);
    if (entry.flag == TT_EXACT) return true;
    if (entry.flag == TT_LOWER && score >= beta) return true;
    if (entry.flag == TT_UPPER && score <= alpha) return true;
    return false;
}

void storeTT(uint64_t key, int depth, int ply, int score, TTFlag flag, const Move& bestMove) {
    TTEntry& entry = ttEntry(key);
    const TTGeneration generation = currentTTGeneration();
#if !CHILO_TT_ALWAYS_OVERWRITE
    if (entry.key != key &&
        entry.key != 0 &&
        entry.generation == generation &&
        entry.depth > depth) {
        return;
    }
#endif

    entry.key = key;
    entry.bestMove = bestMove;
    entry.score = static_cast<int16_t>(scoreToTT(score, ply));
    entry.depth = static_cast<uint8_t>(std::max(depth, 0));
    entry.flag = flag;
    entry.generation = generation;
}

void clearSearchHeuristics() {
    for (int ply = 0; ply < MAX_SEARCH_DEPTH; ply++) {
        activeSearch->killers[ply][0] = Move{};
        activeSearch->killers[ply][1] = Move{};
    }
    for (int color = 0; color < 2; color++) {
        for (int from = 0; from < 64; from++) {
            for (int to = 0; to < 64; to++) activeSearch->history[color][from][to] = 0;
        }
    }
}

void noteQuietBetaCutoff(Color side, int ply, const Move& move, int depth) {
    if (ply < MAX_SEARCH_DEPTH && !movesEqual(move, activeSearch->killers[ply][0])) {
        activeSearch->killers[ply][1] = activeSearch->killers[ply][0];
        activeSearch->killers[ply][0] = move;
    }

    int& history = activeSearch->history[side][move.from()][move.to()];
    history += depth * depth;
    if (history > 1000000) history = 1000000;
}

int moveOrderScore(const Position& pos, const Move& move, const Move* preferredMove, int ply) {
    if (preferredMove != nullptr && movesEqual(move, *preferredMove)) return 1000000;

    // ordB: good captures lead, then every promotion, then quiet killers.
    // Capture-promotions are in the promotion group even if SEE is negative.
    if (isCaptureMove(pos, move) && staticExchangeEvalIsNonNegative(pos, move)) {
        return 900000 + captureOrderScore(pos, move);
    }

    if (move.promotion() != EMPTY) return 875000 + moveValueGuess(move.promotion());

    if (isCaptureMove(pos, move)) return 100000 + captureOrderScore(pos, move);

    if (isQuietMove(pos, move)) {
        if (ply < MAX_SEARCH_DEPTH && movesEqual(move, activeSearch->killers[ply][0])) return 850000;
        if (ply < MAX_SEARCH_DEPTH && movesEqual(move, activeSearch->killers[ply][1])) return 800000;
    }

    int score = 200000;
    if (isQuietMove(pos, move)) {
        score += std::min(activeSearch->history[pos.state.sideToMove][move.from()][move.to()], 30000);
    }

    if (move.isCastle()) score += 1000;
    return score;
}

int qsMoveOrderScore(const Position& pos, const Move& move) {
    if (isCaptureMove(pos, move)) return 100000 + captureOrderScore(pos, move);
    if (move.promotion() != EMPTY) return 50000 + moveValueGuess(move.promotion());
    return 0;
}

void orderMoves(const Position& pos, Move* moves, int count, const Move* preferredMove, int ply) {
    int scores[MAX_MOVES];
    for (int i = 0; i < count; i++) scores[i] = moveOrderScore(pos, moves[i], preferredMove, ply);

    for (int i = 1; i < count; i++) {
        Move move = moves[i];
        int score = scores[i];
        int j = i - 1;
        while (j >= 0 && scores[j] < score) {
            moves[j + 1] = moves[j];
            scores[j + 1] = scores[j];
            j--;
        }
        moves[j + 1] = move;
        scores[j + 1] = score;
    }
}

void orderQSMoves(const Position& pos, Move* moves, int count, bool* checkingMoves = nullptr) {
    int scores[MAX_MOVES];
    for (int i = 0; i < count; i++) scores[i] = qsMoveOrderScore(pos, moves[i]);

    for (int i = 1; i < count; i++) {
        Move move = moves[i];
        int score = scores[i];
        const bool givesCheck = checkingMoves && checkingMoves[i];
        int j = i - 1;
        while (j >= 0 && scores[j] < score) {
            moves[j + 1] = moves[j];
            scores[j + 1] = scores[j];
            if (checkingMoves) checkingMoves[j + 1] = checkingMoves[j];
            j--;
        }
        moves[j + 1] = move;
        scores[j + 1] = score;
        if (checkingMoves) checkingMoves[j + 1] = givesCheck;
    }
}

int terminalScore(const Position& pos, int ply) {
    if (inCheck(pos, pos.state.sideToMove)) return -SEARCH_MATE_SCORE + ply;
    return 0;
}

void initSearchNnueState(const Position& pos, SearchNnueState& state) {
    state.frames.clear();
    state.frames.reserve(MAX_SEARCH_DEPTH + 8);
    state.frames.resize(1);
    initNnueAccumulator(pos, state.frames[0]);
}

void ensureSearchNnueFrame(SearchNnueState& state, int nnuePly) {
    assert(nnuePly >= 0);
    if (static_cast<std::size_t>(nnuePly) >= state.frames.size()) {
        state.frames.resize(static_cast<std::size_t>(nnuePly) + 1);
    }
}

const NnueAccumulator& searchNnueFrame(const SearchNnueState& state, int nnuePly) {
    assert(nnuePly >= 0);
    assert(static_cast<std::size_t>(nnuePly) < state.frames.size());
    return state.frames[static_cast<std::size_t>(nnuePly)];
}

void copySearchNnueFrame(const NnueAccumulator& source, NnueAccumulator& target) {
    target.generation = source.generation;
    target.hiddenSize = source.hiddenSize;
    target.valid = source.valid;
    if (target.values.size() != source.values.size()) {
        target.values.resize(source.values.size());
    }
    std::copy(source.values.begin(), source.values.end(), target.values.begin());
}

int childPieceCountAfterMove(const Position& pos, const Move& move) {
    int pieceCount = __builtin_popcountll(pos.occupancyAll);
    return capturedPieceForMove(pos, move) == EMPTY ? pieceCount : pieceCount - 1;
}

void prepareChildSearchNnue(SearchNnueState& state, int parentNnuePly, const NnueMoveDelta& delta) {
    assert(parentNnuePly >= 0);
    ensureSearchNnueFrame(state, parentNnuePly + 1);
    NnueAccumulator& child = state.frames[static_cast<std::size_t>(parentNnuePly + 1)];
    copySearchNnueFrame(searchNnueFrame(state, parentNnuePly), child);
    applyNnueDelta(child, delta);
}

int evaluateSearchPosition(const Position& pos, const SearchNnueState& state, int nnuePly) {
    int score = __builtin_popcountll(pos.occupancyAll) <= NNUE_REBUILD_PIECE_THRESHOLD
        ? evaluate(pos) : evaluateWithAccumulator(pos, searchNnueFrame(state, nnuePly));
    if (activeSearch->searchParameters.rule50EvalDamping)
        score = static_cast<int>(static_cast<int64_t>(score) *
            (200 - std::clamp(pos.state.halfMove, 0, 100)) / 200);
    return activeSearch->useSyzygy ? std::clamp(score, -SEARCH_TB_SCORE + 1, SEARCH_TB_SCORE - 1) : score;
}

void addSearchStats(SearchStats& target, const SearchStats& source) {
    target.tt.probes += source.tt.probes;
    target.tt.hits += source.tt.hits;
    target.qsTt.probes += source.qsTt.probes;
    target.qsTt.hits += source.qsTt.hits;
    target.tbProbes += source.tbProbes;
    target.tbHits += source.tbHits;
    target.tbCutoffs += source.tbCutoffs;
    target.lmrReductions += source.lmrReductions;
    target.lmrDepthScaledScouts += source.lmrDepthScaledScouts;
    target.lmrResearches += source.lmrResearches;
    target.lmrInCheckReductions += source.lmrInCheckReductions;
    target.lmrPvReductions += source.lmrPvReductions;
    target.lmrPvResearches += source.lmrPvResearches;
    target.lmrPvClipLimitedMoves += source.lmrPvClipLimitedMoves;
    target.qnodes += source.qnodes;
    target.qcheckNodes += source.qcheckNodes;
    target.qnormalNodes += source.qnormalNodes;
    target.qMovesGenerated += source.qMovesGenerated;
    target.qSeeSkipped += source.qSeeSkipped;
    target.qDeltaSkipped += source.qDeltaSkipped;
    target.qMovesSearched += source.qMovesSearched;
    target.qStandPatCutoffs += source.qStandPatCutoffs;
    target.qFrontierChecksGenerated += source.qFrontierChecksGenerated;
    target.qFrontierChecksSearched += source.qFrontierChecksSearched;
    target.checkExtensions += source.checkExtensions;
    for (int i = 0; i < 4; i++) {
        target.qCutoffs[i] += source.qCutoffs[i];
        target.nonPvCutoffs[i] += source.nonPvCutoffs[i];
    }
    target.nonPvTtCutoffs += source.nonPvTtCutoffs;
    target.nonPvCaptureCutoffs += source.nonPvCaptureCutoffs;
    target.nonPvKillerCutoffs += source.nonPvKillerCutoffs;
    target.nonPvQuietCutoffs += source.nonPvQuietCutoffs;
    target.nonPvPromotionCutoffs += source.nonPvPromotionCutoffs;
    target.nonPvOtherCutoffs += source.nonPvOtherCutoffs;
    target.nullMoveTries += source.nullMoveTries;
    target.nullMoveCutoffs += source.nullMoveCutoffs;
    target.nullMoveTriesD2 += source.nullMoveTriesD2;
    target.nullMoveCutoffsD2 += source.nullMoveCutoffsD2;
    target.nullMoveTriesD3 += source.nullMoveTriesD3;
    target.nullMoveCutoffsD3 += source.nullMoveCutoffsD3;
    target.nullMoveTriesD4p += source.nullMoveTriesD4p;
    target.nullMoveCutoffsD4p += source.nullMoveCutoffsD4p;
    for (int depth = 1; depth <= MAX_FUTILITY_DEPTH; depth++) {
        target.futilityPrunes[depth] += source.futilityPrunes[depth];
        target.futilityPrunesInCheck[depth] += source.futilityPrunesInCheck[depth];
    }
    for (int depth = 1; depth <= MAX_REVERSE_FUTILITY_DEPTH; depth++) {
        target.reverseFutilityTries[depth] += source.reverseFutilityTries[depth];
        target.reverseFutilityTTHits[depth] += source.reverseFutilityTTHits[depth];
        target.reverseFutilityCutoffs[depth] += source.reverseFutilityCutoffs[depth];
    }
}

void noteQSCutoff(SearchStats& stats, int moveIndex) {
    int bucket = moveIndex;
    if (bucket > 3) bucket = 3;
    stats.qCutoffs[bucket]++;
}

void noteNonPvCutoff(SearchStats& stats, int moveIndex, CutoffMoveType moveType) {
    int bucket = moveIndex;
    if (bucket > 3) bucket = 3;
    stats.nonPvCutoffs[bucket]++;

    switch (moveType) {
        case CUTOFF_TT:
            stats.nonPvTtCutoffs++;
            break;
        case CUTOFF_CAPTURE:
            stats.nonPvCaptureCutoffs++;
            break;
        case CUTOFF_KILLER:
            stats.nonPvKillerCutoffs++;
            break;
        case CUTOFF_QUIET:
            stats.nonPvQuietCutoffs++;
            break;
        case CUTOFF_PROMOTION:
            stats.nonPvPromotionCutoffs++;
            break;
        case CUTOFF_OTHER:
            stats.nonPvOtherCutoffs++;
            break;
    }
}

CutoffMoveType classifyCutoffMove(const Position& pos, const Move& move, const Move* preferredMove, int ply) {
    if (preferredMove != nullptr && movesEqual(move, *preferredMove)) return CUTOFF_TT;
    if (isCaptureMove(pos, move)) return CUTOFF_CAPTURE;
    if (isQuietMove(pos, move)) {
        if (ply < MAX_SEARCH_DEPTH &&
            (movesEqual(move, activeSearch->killers[ply][0]) || movesEqual(move, activeSearch->killers[ply][1]))) {
            return CUTOFF_KILLER;
        }
        if (move.promotion() != EMPTY) return CUTOFF_PROMOTION;
        return CUTOFF_QUIET;
    }
    if (move.promotion() != EMPTY) return CUTOFF_PROMOTION;
    return CUTOFF_OTHER;
}

void noteNullMoveTry(SearchStats& stats, int depth) {
    stats.nullMoveTries++;
    if (depth == 2) stats.nullMoveTriesD2++;
    else if (depth == 3) stats.nullMoveTriesD3++;
    else stats.nullMoveTriesD4p++;
}

void noteNullMoveCutoff(SearchStats& stats, int depth) {
    stats.nullMoveCutoffs++;
    if (depth == 2) stats.nullMoveCutoffsD2++;
    else if (depth == 3) stats.nullMoveCutoffsD3++;
    else stats.nullMoveCutoffsD4p++;
}

bool hasRepetition(const Position& pos, int requiredOccurrences, bool allowSearchCycle = false) {
    if (!activeSearch->drawHistoryInitialized) return false;
    int occurrences = 1;
    for (int i = activeSearch->lastValid - 2; i >= activeSearch->lastIrreversible; i -= 2) {
        if (activeSearch->drawHistory[i] != pos.state.hashKey) continue;
        // The last real position is the root. Only a cycle entirely below it
        // is a twofold search draw.
        if (++occurrences >= requiredOccurrences || (allowSearchCycle && i > activeSearch->lastReal)) return true;
    }
    return false;
}

// Cheap rule checks precede stop fallback, TB probing, TT and NNUE inference.
// Null subtrees contain synthetic turns and cannot establish a rule draw.
bool searchEntryDraw(const Position& pos, int ply, SearchLeaf* leaf, int& score,
                     bool allowSearchCycle = true) {
    if (activeSearch->nullDepth) return false;
    if (!isDrawByFiftyMove(pos) && !hasRepetition(pos, 3, allowSearchCycle)) return false;
    const bool checked = inCheck(pos, pos.state.sideToMove);
    Move legal[MAX_MOVES];
    score = checked && genLegalMoves(pos, legal) == 0 ? terminalScore(pos, ply) : 0;
    setLeaf(leaf, pos, score, checked, true);
    return true;
}

// WDL ranking is theoretical. Adjudicate immediate outcomes using
// the actual child position and game history before comparing move classes.
SyzygyRootMove classifySyzygyMove(Position& pos, Move move, SyzygyWdl theoretical,
                                 int repetitionOccurrences) {
    SyzygyRootMove row{move, theoretical, syzygyOutcome(theoretical)};
    const auto moveInfo = historyMoveInfo(pos, move);
    UndoState state;
    doMove(pos, move, state);
    int savedLastValid = 0, savedLastIrreversible = 0;
    pushSearchHistory(pos.state.hashKey, moveIsIrreversible(moveInfo, packCastling(pos)),
                      savedLastValid, savedLastIrreversible);
    Move replies[MAX_MOVES];
    if (genLegalMoves(pos, replies) == 0) {
        const bool mate = inCheck(pos, pos.state.sideToMove);
        row.outcome = mate ? 1 : 0;
        row.source = mate ? SyzygyRootOutcome::Mate : SyzygyRootOutcome::Stalemate;
    } else if (isDrawByFiftyMove(pos)) {
        row.outcome = 0;
        row.source = SyzygyRootOutcome::FiftyMove;
    } else if (hasRepetition(pos, repetitionOccurrences)) {
        row.outcome = 0;
        row.source = SyzygyRootOutcome::Repetition;
    }
    popSearchHistory(savedLastValid, savedLastIrreversible);
    undo(pos, move, state);
    return row;
}

// Exact tablebase outcomes provide bounds on numeric search values. Keep the
// ordinary root search and mate-distance machinery; never fabricate a PV/leaf.
struct TbBounds { int lower = -INF_SCORE, upper = INF_SCORE; bool cutoff = false; int score = 0; };
TbBounds tablebaseBounds(Position& pos, int ply, int alpha, int beta, uint64_t& nodes,
                        SearchStats& stats, SearchLeaf* leaf, bool qs) {
    TbBounds bounds;
    if (!activeSearch->useSyzygy || activeSearch->nullDepth || shouldStop()) return bounds;
    if (!syzygyEligible(pos)) return bounds;
    Move legal[MAX_MOVES];
    if (genLegalMoves(pos, legal) == 0) {
        bounds.cutoff = true; bounds.score = terminalScore(pos, ply);
        setLeaf(leaf, pos, bounds.score, inCheck(pos,pos.state.sideToMove), true);
        countNode(nodes); if (qs) ++stats.qnodes;
        return bounds;
    }
    ++stats.tbProbes;
    SyzygyWdl wdl = probeSyzygyWdl(pos);
    if (wdl == SyzygyWdl::Unavailable) return bounds;
    ++stats.tbHits;
    const int outcome = syzygyOutcome(wdl);
    if (outcome > 0) bounds.lower = SEARCH_TB_SCORE;
    else if (outcome < 0) bounds.upper = -SEARCH_TB_SCORE;
    else bounds.lower = bounds.upper = 0;
    if (!outcome || bounds.lower >= beta || bounds.upper <= alpha) {
        bounds.cutoff = true;
        bounds.score = !outcome ? 0 : outcome > 0 ? bounds.lower : bounds.upper;
        if (leaf) leaf->valid = false;
        ++stats.tbCutoffs; countNode(nodes); if (qs) ++stats.qnodes;
    }
    return bounds;
}

int quiescenceTerminalScore(const Position& pos, int ply, bool checked, SearchLeaf* leaf) {
    const int score = checked ? terminalScore(pos, ply) : 0;
    setLeaf(leaf, pos, score, checked, true);
    return score;
}

int generateQuiescenceMoves(Position& pos, Move* moves, bool* checkingMoves, bool inCheckNow,
                            SearchStats& stats) {
    if (!checkingMoves) return genLegalQsMoves(pos, moves, inCheckNow);

    const int legalCount = genLegalMoves(pos, moves);
    int kept = 0;
    for (int i = 0; i < legalCount; ++i) {
        const Move move = moves[i];
        const bool tactical = isTacticalMove(pos, move);
        UndoState undoState;
        doMove(pos, move, undoState);
        const bool givesCheck = inCheck(pos, pos.state.sideToMove);
        undo(pos, move, undoState);
        if (!tactical && !givesCheck) continue;
        if (givesCheck) ++stats.qFrontierChecksGenerated;
        checkingMoves[kept] = givesCheck;
        moves[kept++] = move;
    }
    return kept;
}

int quiescenceBody(Position& pos, SearchNnueState& nnueState, int ply, int nnuePly, bool inCheckNow,
                  int alpha, int beta, uint64_t& nodes, SearchStats& stats, SearchLeaf* leaf,
                  bool frontierChecks);
int quiescence(Position& pos, SearchNnueState& nnueState, int ply, int nnuePly, int alpha, int beta,
               uint64_t& nodes, SearchStats& stats, SearchLeaf* leaf, bool probeHorizonTt = false,
               bool frontierChecks = false) {
    int drawScore = 0;
    if (searchEntryDraw(pos, ply, leaf, drawScore)) return drawScore;
    const bool inCheckNow = inCheck(pos, pos.state.sideToMove);
    if (shouldStop()) {
        if (inCheckNow) {
            if (leaf) leaf->valid = false;
            return alpha;
        }
        int score = evaluateSearchPosition(pos, nnueState, nnuePly);
        setLeaf(leaf, pos, score, false, false);
        return score;
    }
    // A live checked node must establish its bound by searching evasions.
    if (inCheckNow)
        return quiescenceBody(pos, nnueState, ply, nnuePly, true, alpha, beta, nodes, stats, leaf, frontierChecks);
    const auto bounds = tablebaseBounds(pos, ply, alpha, beta, nodes, stats, leaf, true);
    if (bounds.cutoff) return bounds.score;
    // Preserve alpha-beta's non-PV horizon TT cutoffs, after entry/TB checks.
    Move ttMove{};
    int ttScore = 0;
    bool ttHit = false;
    if (probeHorizonTt && probeTT(searchTTKey(pos), 0, ply, alpha, beta, ttMove, ttScore, ttHit, stats.qsTt)) {
        if (!hasAnyLegalMove(pos))
            return quiescenceTerminalScore(pos, ply, false, leaf);
        if (leaf) leaf->valid = false;
        return std::clamp(ttScore, bounds.lower, bounds.upper);
    }
    int score = quiescenceBody(pos, nnueState, ply, nnuePly, false, alpha, beta, nodes, stats, leaf, frontierChecks);
    int bounded = std::clamp(score, bounds.lower, bounds.upper);
    if (bounded != score && leaf) leaf->valid = false;
    return bounded;
}

int quiescenceBody(Position& pos, SearchNnueState& nnueState, int ply, int nnuePly, bool inCheckNow,
                  int alpha, int beta, uint64_t& nodes, SearchStats& stats, SearchLeaf* leaf,
                  bool frontierChecks) {
    countNode(nodes);
    stats.qnodes++;
    if (inCheckNow) stats.qcheckNodes++;
    else stats.qnormalNodes++;
    int standPat = 0;
    SearchLeaf bestLeaf{};

    if (!inCheckNow) {
        standPat = evaluateSearchPosition(pos, nnueState, nnuePly);
        if (standPat >= beta) {
            if (!hasAnyLegalMove(pos))
                return quiescenceTerminalScore(pos, ply, false, leaf);
            stats.qStandPatCutoffs++;
            setLeaf(leaf, pos, standPat, false, false);
            return beta;
        }
        if (standPat > alpha) {
            alpha = standPat;
            setLeaf(&bestLeaf, pos, standPat, false, false);
        }
    }

    Move moves[MAX_MOVES];
    bool checkingMoves[MAX_MOVES];
    bool* frontierMoveChecks = frontierChecks && !inCheckNow ? checkingMoves : nullptr;
    const int moveCount = generateQuiescenceMoves(pos, moves, frontierMoveChecks, inCheckNow, stats);
    stats.qMovesGenerated += moveCount;
    if (moveCount == 0) {
        // An empty tactical move list also occurs in ordinary quiet positions.
        if (inCheckNow || !hasAnyLegalMove(pos))
            return quiescenceTerminalScore(pos, ply, inCheckNow, leaf);
        setLeaf(leaf, pos, standPat, false, false);
        return alpha;
    }

    orderQSMoves(pos, moves, moveCount, frontierMoveChecks);

    int searchedMoveIndex = 0;
    for (int i = 0; i < moveCount; i++) {
        const Move& move = moves[i];
        const bool frontierCheck = frontierMoveChecks && frontierMoveChecks[i];
        if (!inCheckNow && !frontierCheck) {
            const Piece captured = capturedPieceForMove(pos, move);
            if (captured != EMPTY && !staticExchangeEvalIsNonNegative(pos, move)) {
                stats.qSeeSkipped++;
                continue;
            }
            if (captured != EMPTY && move.promotion() == EMPTY &&
                standPat + deltaCaptureGain(captured) + DELTA_MARGIN < alpha) {
                UndoState checkUndo;
                doMove(pos, move, checkUndo);
                const bool givesCheck = inCheck(pos, pos.state.sideToMove);
                undo(pos, move, checkUndo);
                if (!givesCheck) {
                    stats.qDeltaSkipped++;
                    continue;
                }
            }
        }

        int cutoffMoveIndex = searchedMoveIndex++;
        stats.qMovesSearched++;
        if (frontierCheck) ++stats.qFrontierChecksSearched;
        bool childUsesNnue = childPieceCountAfterMove(pos, move) > NNUE_REBUILD_PIECE_THRESHOLD;
        NnueMoveDelta nnueDelta{};
        if (childUsesNnue) nnueDelta = makeNnueMoveDelta(pos, move);
        HistoryMoveInfo moveInfo = historyMoveInfo(pos, move);
        UndoState undoState;
        doMove(pos, move, undoState);
        int savedLastValid = 0, savedLastIrreversible = 0;
        pushSearchHistory(pos.state.hashKey, moveIsIrreversible(moveInfo, packCastling(pos)),
                          savedLastValid, savedLastIrreversible);
        int childNnuePly = nnuePly;
        if (childUsesNnue) {
            prepareChildSearchNnue(nnueState, nnuePly, nnueDelta);
            childNnuePly = nnuePly + 1;
        }
        SearchLeaf childLeaf{};
        // Carry the allowance through initial forced evasions. The first
        // non-checked QS node uses it up, even on its capture branches.
        int score = -quiescence(pos, nnueState, ply + 1, childNnuePly, -beta, -alpha, nodes, stats, &childLeaf,
                                false, frontierChecks && inCheckNow);
        popSearchHistory(savedLastValid, savedLastIrreversible);
        undo(pos, move, undoState);

        if (shouldStop()) return alpha;
        if (score >= beta) {
            noteQSCutoff(stats, cutoffMoveIndex);
            if (leaf != nullptr) {
                if (childLeaf.valid) *leaf = childLeaf;
                else leaf->valid = false;
            }
            return beta;
        }
        if (score > alpha) {
            alpha = score;
            if (childLeaf.valid) bestLeaf = childLeaf;
            else bestLeaf.valid = false;
        }
    }

    if (leaf != nullptr) {
        if (bestLeaf.valid) *leaf = bestLeaf;
        else if (!inCheckNow) setLeaf(leaf, pos, standPat, false, false);
        else leaf->valid = false;
    }
    return alpha;
}

bool canExtendCheck(int depth, int ply) {
    return ply > 0 && depth >= 0 && depth < MAX_SEARCH_DEPTH - ply;
}

int checkingMoveSEE(const Position& after, const Move& move, Piece capturedPiece) {
    int target = move.to();
    if (move.isCastle()) target += F(target) == 6 ? -1 : 1;
    const Piece occupant = pieceAt(after, target);
    if (pt(occupant) == 6) return 0; // A legal king move cannot be recaptured.
    SeeState state{};
    initSeeState(after, state);
    return moveValueGuess(capturedPiece) + promotionGain(move) -
           seeGain(state, target, after.state.sideToMove, occupant);
}

int alphaBetaBody(Position& pos, SearchNnueState& nnueState, int depth, int ply, int nnuePly, int alpha, int beta,
              bool isPv, bool allowNull, bool allowDrawChecks, uint64_t& nodes, SearchStats& stats,
              Move pvTable[MAX_SEARCH_DEPTH][MAX_SEARCH_DEPTH],
              int pvLength[MAX_SEARCH_DEPTH], SearchLeaf* leaf);
int alphaBeta(Position& pos, SearchNnueState& nnueState, int depth, int ply, int nnuePly, int alpha, int beta,
              bool isPv, bool allowNull, bool allowDrawChecks, uint64_t& nodes, SearchStats& stats,
              Move pvTable[MAX_SEARCH_DEPTH][MAX_SEARCH_DEPTH],
              int pvLength[MAX_SEARCH_DEPTH], SearchLeaf* leaf, bool extendCheck) {
    pvLength[ply] = 0;
    if (extendCheck) {
        ++depth;
        ++stats.checkExtensions;
    }
    // Quiescence owns its entry checks.
    if (depth <= 0) {
        return quiescence(pos, nnueState, ply, nnuePly, alpha, beta, nodes, stats, leaf, !isPv,
                          activeSearch->searchParameters.qsFrontierChecks);
    }
    int drawScore = 0;
    if (allowDrawChecks && searchEntryDraw(pos, ply, leaf, drawScore)) return drawScore;
    if (shouldStop()) {
        int score = evaluateSearchPosition(pos, nnueState, nnuePly);
        setLeaf(leaf, pos, score, inCheck(pos, pos.state.sideToMove), false);
        return score;
    }
    const auto bounds = tablebaseBounds(pos, ply, alpha, beta, nodes, stats, leaf, false);
    if (bounds.cutoff) { pvLength[ply] = 0; return bounds.score; }
    int score = alphaBetaBody(pos, nnueState, depth, ply, nnuePly, alpha, beta,
        isPv, allowNull, allowDrawChecks, nodes, stats, pvTable, pvLength, leaf);
    int bounded = std::clamp(score, bounds.lower, bounds.upper);
    if (bounded != score && leaf) leaf->valid = false;
    return bounded;
}

int alphaBetaBody(Position& pos, SearchNnueState& nnueState, int depth, int ply, int nnuePly, int alpha, int beta,
              bool isPv, bool allowNull, bool allowDrawChecks, uint64_t& nodes, SearchStats& stats,
              Move pvTable[MAX_SEARCH_DEPTH][MAX_SEARCH_DEPTH],
              int pvLength[MAX_SEARCH_DEPTH], SearchLeaf* leaf) {
    Move ttMove{};
    int ttScore = 0;
    bool ttHit = false;
    const uint64_t ttKey = searchTTKey(pos);
    if (!isPv && probeTT(ttKey, depth, ply, alpha, beta, ttMove, ttScore, ttHit, stats.tt)) {
        if (leaf != nullptr) leaf->valid = false;
        return ttScore;
    }

    countNode(nodes);
    const int alphaOriginal = alpha;
    const bool inCheckNow = inCheck(pos, pos.state.sideToMove);
    Move moves[MAX_MOVES];
    int staticEval = 0;
    bool haveStaticEval = false;
    if (activeSearch->searchParameters.reverseFutilityEnabled &&
        chilo_search_detail::reverseFutilityEligible(
            activeSearch->searchParameters.reverseFutilityEnabled, depth, ply,
            isPv, inCheckNow, beta, hasNonPawnMaterial(pos, pos.state.sideToMove),
            activeSearch->searchParameters.reverseFutilityMaxDepth)) {
        staticEval = evaluateSearchPosition(pos, nnueState, nnuePly);
        haveStaticEval = true;
        if (!isMateScore(staticEval)) {
            stats.reverseFutilityTries[depth]++;
            if (ttHit) stats.reverseFutilityTTHits[depth]++;
            const auto outcome = chilo_search_detail::reverseFutilityDecision(
                pos, depth, staticEval, beta,
                activeSearch->searchParameters.reverseFutilityMarginPerDepth,
                activeSearch->searchParameters.reverseFutilityMarginModel, ttHit);
            if (outcome == chilo_search_detail::ReverseFutilityOutcome::Stalemate) {
                setLeaf(leaf, pos, 0, false, true);
                return 0;
            }
            if (outcome == chilo_search_detail::ReverseFutilityOutcome::FailHigh) {
                stats.reverseFutilityCutoffs[depth]++;
                // This is a speculative bound, not a searched leaf or TT result.
                if (leaf != nullptr) leaf->valid = false;
                return beta;
            }
        }
    }

    bool tryNullMove = allowNull && !isPv && !inCheckNow && depth >= 2
                    && hasNonPawnMaterial(pos, pos.state.sideToMove);
    int nullChildDepth = depth - 1 - (depth > 10 ? DEEP_NULL_MOVE_REDUCTION : NULL_MOVE_REDUCTION);
    if constexpr (CHILO_NMP_GATED_DYNAMIC != 0) {
        if (tryNullMove && beta >= CHILO_NMP_MIN_BETA) {
            if (!haveStaticEval) {
                staticEval = evaluateSearchPosition(pos, nnueState, nnuePly);
                haveStaticEval = true;
            }
            tryNullMove = chilo_search_detail::gatedNullMoveEligible(staticEval, beta, depth);
            if (tryNullMove) nullChildDepth = depth - chilo_search_detail::gatedNullMoveReduction(staticEval, beta, depth);
        } else tryNullMove = false;
    }
    if (tryNullMove) {
        noteNullMoveTry(stats, depth);
        NullMoveState nullState;
        doNullMove(pos, nullState);
        ++activeSearch->nullDepth;
        int score = -alphaBeta(pos, nnueState, nullChildDepth, ply + 1, nnuePly, -beta, -beta + 1,
                               false, false, false, nodes, stats, pvTable, pvLength, nullptr, false);
        --activeSearch->nullDepth;
        undoNullMove(pos, nullState);
        if (shouldStop()) return alpha;
        if (score >= beta) {
            noteNullMoveCutoff(stats, depth);
            storeTT(ttKey, depth, ply, beta, TT_LOWER, ttMove);
            if (leaf != nullptr) leaf->valid = false;
            return beta;
        }
    }

    const int moveCount = genLegalMoves(pos, moves);
    if (moveCount == 0) {
        int score = terminalScore(pos, ply);
        setLeaf(leaf, pos, score, inCheckNow, true);
        return score;
    }

    orderMoves(pos, moves, moveCount, isValidMove(ttMove) ? &ttMove : nullptr, ply);

    Move bestMove = moves[0];
    SearchLeaf bestLeaf{};
    bool allowFutility = !isPv && depth <= activeSearch->searchParameters.futilityMaxDepth;
    if (allowFutility && !haveStaticEval) staticEval = evaluateSearchPosition(pos, nnueState, nnuePly);
#ifdef CHILO_FUTILITY_SITE_COLLECT
    const bool allowFutilitySiteCollection =
        activeSearch->futilitySiteCallback != nullptr && ply > 0 && !isPv && !inCheckNow &&
        depth >= 1 && depth <= activeSearch->futilitySiteMaxDepth && beta > activeSearch->futilitySiteMinBeta &&
        hasNonPawnMaterial(pos, pos.state.sideToMove);
    bool reportedFutilitySite = false;
#endif

    const auto* const depthReductions = activeSearch->lmrDepthReductions.get();
    const auto& quietReductions = depthReductions
        ? depthReductions->atDepth(depth) : chilo_search_detail::logQuietReductions;
    int quietMoveCount = 0;
    for (int i = 0; i < moveCount; i++) {
        const Move& move = moves[i];
        bool quiet = isQuietMove(pos, move);
        // Log scheme includes castling among non-capture/non-promotion moves.
        // Count exempt and futility-pruned quiets too, before any continue.
        const bool lmrQuiet = !isTacticalMove(pos, move);
        const int quietIndex = lmrQuiet ? quietMoveCount++ : -1;
        const bool passedPawnMove = lmrQuiet && chilo_search_detail::isPassedPawnMove(pos, move);
        CutoffMoveType cutoffMoveType =
            classifyCutoffMove(pos, move, isValidMove(ttMove) ? &ttMove : nullptr, ply);
        HistoryMoveInfo moveInfo = historyMoveInfo(pos, move);

#ifdef CHILO_FUTILITY_SITE_COLLECT
        const bool possibleFutilitySite =
            allowFutilitySiteCollection && !reportedFutilitySite && i > 0 && quiet;
        std::string futilitySiteFen;
        if (possibleFutilitySite) futilitySiteFen = positionToFEN(pos);
#endif

        bool childUsesNnue = childPieceCountAfterMove(pos, move) > NNUE_REBUILD_PIECE_THRESHOLD;
        NnueMoveDelta nnueDelta{};
        if (childUsesNnue) nnueDelta = makeNnueMoveDelta(pos, move);
        UndoState undoState;
        doMove(pos, move, undoState);
        int savedLastValid = 0;
        int savedLastIrreversible = 0;
        pushSearchHistory(pos.state.hashKey, moveIsIrreversible(moveInfo, packCastling(pos)),
                          savedLastValid, savedLastIrreversible);
        bool givesCheck = inCheck(pos, pos.state.sideToMove);

#ifdef CHILO_FUTILITY_SITE_COLLECT
        if (possibleFutilitySite && !givesCheck) {
            activeSearch->futilitySiteCallback(futilitySiteFen, activeSearch->futilitySiteUserData);
            reportedFutilitySite = true;
        }
#endif

        if (allowFutility && i > 0 && quiet && !givesCheck &&
            static_cast<int64_t>(staticEval) + activeSearch->searchParameters.futilityMargins[depth] <= alpha) {
            stats.futilityPrunes[depth]++;
            if (inCheckNow) stats.futilityPrunesInCheck[depth]++;
            popSearchHistory(savedLastValid, savedLastIrreversible);
            undo(pos, move, undoState);
            continue;
        }

        int childNnuePly = nnuePly;
        if (childUsesNnue) {
            prepareChildSearchNnue(nnueState, nnuePly, nnueDelta);
            childNnuePly = nnuePly + 1;
        }
        int score = 0;
        int fullDepth = depth - 1;
        // Checking moves use fullDepth in both the scout and any re-search.
        const bool extendCheck = givesCheck && canExtendCheck(fullDepth, ply + 1) &&
            checkingMoveSEE(pos, move, moveInfo.capturedPiece) >= 0;
        int searchDepth = fullDepth;
        bool reduced = false;
        SearchLeaf childLeaf{};

        if (chilo_search_detail::logQuietLmrEligible(depth, ply,
                lmrQuiet, passedPawnMove, givesCheck, i)) {
            const int nominal = quietReductions[quietIndex];
            if (isPv && nominal > depth - 2) ++stats.lmrPvClipLimitedMoves;
            searchDepth = chilo_search_detail::logQuietChildDepthFromNominal(fullDepth, nominal, isPv);
            if (depthReductions && searchDepth != chilo_search_detail::logQuietChildDepth(fullDepth, quietIndex, isPv))
                ++stats.lmrDepthScaledScouts;
            reduced = searchDepth < fullDepth;
        }

        assert(!reduced || i > 0);
        if (reduced) {
            if (isPv) ++stats.lmrPvReductions;
            ++stats.lmrReductions;
            if (inCheckNow) ++stats.lmrInCheckReductions;
        }
        if (i == 0) {
            score = -alphaBeta(pos, nnueState, fullDepth, ply + 1, childNnuePly, -beta, -alpha, isPv, true, allowDrawChecks,
                               nodes, stats, pvTable, pvLength, &childLeaf, extendCheck);
        } else {
            score = -alphaBeta(pos, nnueState, searchDepth, ply + 1, childNnuePly, -alpha - 1, -alpha,
                               false, true, allowDrawChecks, nodes, stats, pvTable, pvLength, &childLeaf, extendCheck);
            if (score > alpha && reduced) {
                ++stats.lmrResearches;
                if (isPv) ++stats.lmrPvResearches;
                score = -alphaBeta(pos, nnueState, fullDepth, ply + 1, childNnuePly, -alpha - 1, -alpha,
                                   false, true, allowDrawChecks, nodes, stats, pvTable, pvLength, &childLeaf, extendCheck);
            }
            if (score > alpha) {
                score = -alphaBeta(pos, nnueState, fullDepth, ply + 1, childNnuePly, -beta, -alpha,
                                   isPv, true, allowDrawChecks, nodes, stats, pvTable, pvLength, &childLeaf, extendCheck);
            }
        }
        popSearchHistory(savedLastValid, savedLastIrreversible);
        undo(pos, move, undoState);

        if (shouldStop()) return alpha;
        if (score > alpha) {
            alpha = score;
            bestMove = move;
            if (childLeaf.valid) bestLeaf = childLeaf;
            else bestLeaf.valid = false;
            pvTable[ply][0] = move;
            for (int j = 0; j < pvLength[ply + 1]; j++) pvTable[ply][j + 1] = pvTable[ply + 1][j];
            pvLength[ply] = pvLength[ply + 1] + 1;
        }
        if (score >= beta) {
            if (!isPv) noteNonPvCutoff(stats, i, cutoffMoveType);
            if (quiet) noteQuietBetaCutoff(pos.state.sideToMove, ply, move, depth);
            storeTT(ttKey, depth, ply, beta, TT_LOWER, move);
            if (leaf != nullptr) {
                if (childLeaf.valid) *leaf = childLeaf;
                else leaf->valid = false;
            }
            return beta;
        }
    }

    TTFlag flag = alpha > alphaOriginal ? TT_EXACT : TT_UPPER;
    storeTT(ttKey, depth, ply, alpha, flag, bestMove);
    if (leaf != nullptr) {
        if (bestLeaf.valid) *leaf = bestLeaf;
        else leaf->valid = false;
    }
    return alpha;
}

}  // namespace

std::array<int, 5> searchPieceValues() {
    return {moveValueGuess(W_PAWN), moveValueGuess(W_KNIGHT), moveValueGuess(W_BISHOP),
            moveValueGuess(W_ROOK), moveValueGuess(W_QUEEN)};
}

int staticExchangeEval(const Position& pos, const Move& move) {
    SeeMoveInfo info = makeSeeMoveInfo(pos, move);
    return staticExchangeEvalExact(pos, move, info);
}

std::vector<MoveOrderingEntry> collectMoveOrderingDiagnostics(
    const Position& pos,
    MoveOrderingMode mode,
    const Move* preferredMove,
    int ply) {
    Move moves[MAX_MOVES];
    bool qsMode = mode == MoveOrderingMode::Quiescence;
    bool inCheckNow = inCheck(pos, pos.state.sideToMove);
    int moveCount = qsMode ? genLegalQsMoves(pos, moves, inCheckNow)
                           : genLegalMoves(pos, moves);

    std::vector<Move> filteredQsMoves;
    if (qsMode && !inCheckNow) {
        int keptCount = 0;
        for (int i = 0; i < moveCount; i++) {
            const Move& move = moves[i];
            if (isCaptureMove(pos, move) && staticExchangeEval(pos, move) < 0) {
                filteredQsMoves.push_back(move);
                continue;
            }
            moves[keptCount++] = move;
        }
        moveCount = keptCount;
    }

    if (qsMode) {
        orderQSMoves(pos, moves, moveCount);
    } else {
        orderMoves(pos, moves, moveCount, preferredMove, ply);
    }

    std::vector<MoveOrderingEntry> result;
    result.reserve(static_cast<std::size_t>(moveCount) + filteredQsMoves.size());
    auto appendEntry = [&](const Move& move, bool filteredByQsSee) {
        bool capture = isCaptureMove(pos, move);
        int see = capture || move.promotion() != EMPTY ? staticExchangeEval(pos, move) : 0;
        result.push_back({
            move,
            pieceAt(pos, move.from()),
            capturedPieceForMove(pos, move),
            see,
            captureOrderScore(pos, move),
            qsMode ? qsMoveOrderScore(pos, move) : moveOrderScore(pos, move, preferredMove, ply),
            capture,
            move.promotion() != EMPTY,
            filteredByQsSee,
        });
    };

    for (int i = 0; i < moveCount; i++) appendEntry(moves[i], false);
    for (const Move& move : filteredQsMoves) appendEntry(move, true);
    return result;
}

SearchResult searchBestMove(Position& pos, const SearchLimits& limits) {
    if (activeSearch->tt.empty()) activeSearch->tt.resize(activeSearch->ttEntries);
    const bool useTb = limits.useSyzygy && syzygyAvailable();
    const bool analysis = limits.collectRootMoveScores || limits.collectRootMoveResults ||
        limits.collectBestMoveLeaf || limits.sampleCallback || limits.futilityMarginSiteResult
#ifdef CHILO_FUTILITY_SITE_COLLECT
        || limits.futilitySiteCallback
#endif
        ;
    const bool dtzRoot = !limits.syzygyWdlOnly;
    const bool waitForRootRanking = dtzRoot && useTb && !analysis;
    const auto generation = syzygyGeneration();
    auto scaling = limits.parameters.lmrDepthScaling;
    if (!chilo_search_detail::validLmrDepthScaling(scaling) ||
        scaling.coefficient == 0.0 || scaling.anchor >= MAX_SEARCH_DEPTH)
        scaling = {};
    const auto previousScaling = activeSearch->searchParameters.lmrDepthScaling;
    const bool lmrChanged = previousScaling.coefficient != scaling.coefficient || previousScaling.anchor != scaling.anchor;
    if (lmrChanged) {
        activeSearch->lmrDepthReductions = scaling.coefficient > 0.0
            ? std::make_unique<chilo_search_detail::LogQuietDepthReductions>(scaling) : nullptr;
        // A terminal root may return before tablebase activation.
        std::fill(activeSearch->tt.begin(), activeSearch->tt.end(), TTEntry{});
    }
    const bool resetTbContext = activeSearch->tbGeneration != generation ||
        activeSearch->playingTablebases != waitForRootRanking ||
        activeSearch->searchParameters.rule50EvalDamping != limits.parameters.rule50EvalDamping;
    auto activateTablebaseSearch = [&](bool useLegacyTb) {
        if (!lmrChanged && (resetTbContext || (!waitForRootRanking && activeSearch->useSyzygy != useLegacyTb))) {
            std::fill(activeSearch->tt.begin(), activeSearch->tt.end(), TTEntry{});
        }
        activeSearch->tbGeneration = generation;
        activeSearch->useSyzygy = useLegacyTb;
        activeSearch->playingTablebases = waitForRootRanking;
    };
    // Choose whether to probe WDL before searching any move. Transition
    // searches share TT bounds between ranked and unranked roots.
    if (!waitForRootRanking)
        activateTablebaseSearch(useTb && limits.syzygyWdlOnly);
    activeSearch->nullDepth = 0;
    activeSearch->stopReason.store(SearchStopReason::None, std::memory_order_relaxed);
    SearchTrace* const searchTrace = limits.trace;
    if (searchTrace != nullptr) *searchTrace = SearchTrace{};
    activeSearch->nodesSearched = 0;
    activeSearch->nodeLimit = limits.nodeLimit;
    activeSearch->searchParameters = limits.parameters;
    activeSearch->searchParameters.lmrDepthScaling = scaling;
    activeSearch->isolateTranspositionTable = limits.isolateTranspositionTable;
    if (limits.futilityMarginSiteResult != nullptr) *limits.futilityMarginSiteResult = FutilityMarginSiteResult{};
#ifdef CHILO_FUTILITY_SITE_COLLECT
    activeSearch->futilitySiteMaxDepth = limits.futilitySiteMaxDepth;
    if (activeSearch->futilitySiteMaxDepth < 0) activeSearch->futilitySiteMaxDepth = 0;
    if (activeSearch->futilitySiteMaxDepth > MAX_FUTILITY_DEPTH) activeSearch->futilitySiteMaxDepth = MAX_FUTILITY_DEPTH;
    activeSearch->futilitySiteMinBeta = limits.futilitySiteMinBeta;
    activeSearch->futilitySiteCallback = limits.futilitySiteCallback;
    activeSearch->futilitySiteUserData = limits.futilitySiteUserData;
#endif
    if (activeSearch->searchParameters.futilityMaxDepth < 0) activeSearch->searchParameters.futilityMaxDepth = 0;
    if (activeSearch->searchParameters.futilityMaxDepth > MAX_FUTILITY_DEPTH) {
        activeSearch->searchParameters.futilityMaxDepth = MAX_FUTILITY_DEPTH;
    }
    activeSearch->useDeadline = limits.movetimeMs > 0;
    if (activeSearch->useDeadline) activeSearch->deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(limits.movetimeMs);
    auto startTime = std::chrono::steady_clock::now();
    const bool collectRootDetails = limits.collectRootMoveResults;
    const bool collectRootScores = limits.collectRootMoveScores || collectRootDetails;
    const bool usePartialRootResult = limits.usePartialRootResult && !collectRootScores &&
                                      limits.sampleCallback == nullptr && limits.futilityMarginSiteResult == nullptr;
    const bool collectBestMoveLeaf = limits.collectBestMoveLeaf || limits.collectRootMoveResults ||
                                     limits.sampleCallback != nullptr;
    const std::string rootFen = limits.sampleCallback != nullptr ? positionToFEN(pos) : std::string();

    clearSearchHeuristics();
    if (!activeSearch->drawHistoryInitialized || activeSearch->drawHistory[activeSearch->lastReal] != pos.state.hashKey) resetDrawHistory(pos);
    activeSearch->lastValid = activeSearch->lastReal;
    beginTTSearch();

    SearchResult result{};
    result.bestMove = Move{};
    result.pvLength = 0;
    result.score = 0;
    result.depth = 0;
    result.nodes = 0;
    result.completedNodes = 0;
    result.elapsedMs = 0;
    result.totalElapsedMs = 0;
    result.completed = true;
    result.hasMove = false;
    clearBestMoveEval(result);

    if (dtzRoot) result.syzygyRoot.interiorMode = SyzygyInteriorMode::Nnue;
    if (searchEntryDraw(pos, 0, nullptr, result.score, false)) {
        if (searchTrace != nullptr) searchTrace->stopReason = SearchStopReason::Terminal;
        if (dtzRoot) result.syzygyRoot.status = SyzygyRootStatus::Terminal;
        result.totalElapsedMs = std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now() - startTime).count();
        return result;
    }

    Move rootMoves[MAX_MOVES];
    int rootCount = genLegalMoves(pos, rootMoves);
    if (rootCount == 0) {
        if (searchTrace != nullptr) searchTrace->stopReason = SearchStopReason::Terminal;
        if (dtzRoot) result.syzygyRoot.status = SyzygyRootStatus::Terminal;
        result.pvLength = 0;
        result.score = terminalScore(pos, 0);
        result.totalElapsedMs = std::chrono::duration_cast<std::chrono::milliseconds>(
                                    std::chrono::steady_clock::now() - startTime)
                                    .count();
        return result;
    }

    int restricted = -1;
    if (limits.restrictRootMove) {
        for (int i = 0; i < rootCount; i++) {
            if (movesEqual(rootMoves[i], limits.rootMove)) {
                restricted = i;
                break;
            }
        }
        if (restricted < 0) {
            if (searchTrace != nullptr) searchTrace->stopReason = SearchStopReason::InvalidRootMove;
            result.completed = false;
            result.totalElapsedMs = std::chrono::duration_cast<std::chrono::milliseconds>(
                                        std::chrono::steady_clock::now() - startTime)
                                        .count();
            return result;
        }
    }

    auto& ranking = result.syzygyRoot;
    bool rootCandidatesReduced = false;
    const int allowedCount = restricted >= 0 ? 1 : rootCount;
    if (dtzRoot) {
        ranking.legalMoves = rootCount;
        ranking.allowedMoves = ranking.admittedMoves = allowedCount;
        if (analysis) {
            ranking.status = SyzygyRootStatus::Analysis;
        } else if (!useTb) {
            ranking.status = SyzygyRootStatus::Unavailable;
        } else {
            SyzygyWdl ranks[MAX_MOVES];
            int distances[MAX_MOVES];
            ranking.status = rankSyzygyRootDtz(pos, rootMoves, rootCount, ranks, distances);
            if (ranking.status == SyzygyRootStatus::Ranked) {
                int bestClass = -2;
                int fastestWin = std::numeric_limits<int>::max();
                ranking.moves.reserve(allowedCount);
                for (int i = 0; i < rootCount; ++i) {
                    if (restricted >= 0 && i != restricted) continue;
                    auto row = classifySyzygyMove(pos, rootMoves[i], ranks[i], 3);
                    row.distance = row.source == SyzygyRootOutcome::Mate ? 1 : distances[i];
                    const bool zeroing = pt(pieceAt(pos, row.move.from())) == 1 || isCaptureMove(pos, row.move);
                    if (row.source == SyzygyRootOutcome::Theoretical && row.outcome != 0 &&
                        !zeroing && pos.state.halfMove + row.distance == 100)
                        ranking.status = SyzygyRootStatus::ClockBoundary;
                    if (row.outcome == 1) fastestWin = std::min(fastestWin, row.distance);
                    bestClass = std::max(bestClass, row.outcome);
                    ranking.moves.push_back(row);
                }
                if (ranking.status == SyzygyRootStatus::Ranked) {
                    rootCount = 0;
                    for (auto& row : ranking.moves) {
                        row.admitted = row.outcome == bestClass &&
                            (bestClass != 1 || row.distance == fastestWin);
                        if (row.admitted) rootMoves[rootCount++] = row.move;
                    }
                    ranking.selectedOutcome = bestClass;
                    ranking.admittedMoves = rootCount;
                    rootCandidatesReduced = rootCount < allowedCount;
                } else {
                    for (auto& row : ranking.moves) row.admitted = true;
                }
            }
        }
    }
    if (restricted >= 0 && ranking.status != SyzygyRootStatus::Ranked) {
        rootMoves[0] = rootMoves[restricted];
        rootCount = 1;
    }
    if (waitForRootRanking) {
        const bool useInteriorWdl = ranking.status != SyzygyRootStatus::Ranked;
        activateTablebaseSearch(useInteriorWdl);
        if (useInteriorWdl) ranking.interiorMode = SyzygyInteriorMode::LegacyWdl;
    }

    result.bestMove = rootMoves[0];
    result.hasMove = true;
    result.pv[0] = rootMoves[0];
    result.pvLength = 1;

    int maxDepth = limits.depth > 0 ? limits.depth : MAX_SEARCH_DEPTH;
    if (maxDepth > MAX_SEARCH_DEPTH) maxDepth = MAX_SEARCH_DEPTH;
    Move preferredMove = result.bestMove;
    Move pvTable[MAX_SEARCH_DEPTH + 1][MAX_SEARCH_DEPTH];
    int pvLength[MAX_SEARCH_DEPTH + 1] = {};
    SearchNnueState nnueState;
    initSearchNnueState(pos, nnueState);

    for (int depth = 1; depth <= maxDepth; depth++) {
        if (shouldStop()) {
            if (searchTrace != nullptr)
                searchTrace->stopReason = activeSearch->stopReason.load(std::memory_order_relaxed);
            break;
        }

        Move iterationMoves[MAX_MOVES];
        for (int i = 0; i < rootCount; i++) iterationMoves[i] = rootMoves[i];
        // A bare FEN does not carry a meaningful root TT/preferred move.
        // The futility-margin trace therefore uses the deterministic ordB
        // ordering without that artificial root preference.
        orderMoves(pos, iterationMoves, rootCount,
                   limits.futilityMarginSiteResult != nullptr ? nullptr : &preferredMove, 0);

        int alpha = -INF_SCORE;
        int beta = INF_SCORE;
        int bestScore = -INF_SCORE;
        Move bestMove = iterationMoves[0];
        Move bestPv[MAX_SEARCH_DEPTH];
        int bestPvLength = 1;
        uint64_t iterationNodes = 0;
        SearchStats iterationStats{};
        bool interrupted = false;
        SearchLeaf bestMoveLeaf{};
        std::vector<RootMoveResult> iterationRootResults;
        if (collectRootScores) iterationRootResults.reserve(rootCount);
        bool prefixSnapshotTaken = false;
        int prefixScore = -INF_SCORE;
        Move prefixBestMove{};
        int prefixMoveCount = 0;

        int rootIndex = 0;
        for (; rootIndex < rootCount; rootIndex++) {
            const Move& move = iterationMoves[rootIndex];
            const bool prefixMove = (isCaptureMove(pos, move) && staticExchangeEvalIsNonNegative(pos, move)) ||
                                    move.promotion() != EMPTY;
            if (!prefixMove && !prefixSnapshotTaken && prefixMoveCount > 0) {
                prefixSnapshotTaken = true;
                prefixScore = alpha;
                prefixBestMove = bestMove;
            }
            HistoryMoveInfo moveInfo = historyMoveInfo(pos, move);
            bool childUsesNnue = childPieceCountAfterMove(pos, move) > NNUE_REBUILD_PIECE_THRESHOLD;
            NnueMoveDelta nnueDelta{};
            if (childUsesNnue) nnueDelta = makeNnueMoveDelta(pos, move);
            UndoState undoState;
            doMove(pos, move, undoState);
            int savedLastValid = 0;
            int savedLastIrreversible = 0;
            pushSearchHistory(pos.state.hashKey, moveIsIrreversible(moveInfo, packCastling(pos)),
                              savedLastValid, savedLastIrreversible);
            int childNnuePly = 0;
            if (childUsesNnue) {
                prepareChildSearchNnue(nnueState, 0, nnueDelta);
                childNnuePly = 1;
            }
            const bool extendCheck = canExtendCheck(depth - 1, 1) && inCheck(pos, pos.state.sideToMove) &&
                checkingMoveSEE(pos, move, moveInfo.capturedPiece) >= 0;
            int score;
            SearchLeaf childLeaf{};
            if (collectRootScores) {
                SearchLeaf* childLeafOut = collectRootDetails ? &childLeaf : nullptr;
                score = -alphaBeta(pos, nnueState, depth - 1, 1, childNnuePly, -INF_SCORE, INF_SCORE, true, true, true,
                                   iterationNodes, iterationStats, pvTable, pvLength, childLeafOut, extendCheck);
            } else {
                if (rootIndex == 0) {
                    SearchLeaf* childLeafOut = collectBestMoveLeaf ? &childLeaf : nullptr;
                    score = -alphaBeta(pos, nnueState, depth - 1, 1, childNnuePly, -beta, -alpha, true, true, true,
                                       iterationNodes, iterationStats, pvTable, pvLength, childLeafOut, extendCheck);
                } else {
                    score = -alphaBeta(pos, nnueState, depth - 1, 1, childNnuePly, -alpha - 1, -alpha, false, true, true,
                                       iterationNodes, iterationStats, pvTable, pvLength, nullptr, extendCheck);
                    if (score > alpha) {
                        SearchLeaf* childLeafOut = collectBestMoveLeaf ? &childLeaf : nullptr;
                        score = -alphaBeta(pos, nnueState, depth - 1, 1, childNnuePly, -beta, -alpha, true, true, true,
                                           iterationNodes, iterationStats, pvTable, pvLength, childLeafOut, extendCheck);
                    }
                }
            }
            popSearchHistory(savedLastValid, savedLastIrreversible);
            undo(pos, move, undoState);

            if (shouldStop()) {
                interrupted = true;
                break;
            }
            if (collectRootScores) {
                RootMoveResult rootResult{};
                rootResult.move = move;
                rootResult.score = score;
                if (collectRootDetails) {
                    rootResult.evalScore = childLeaf.score;
                    rootResult.hasEval = childLeaf.valid;
                    rootResult.evalPieceCount = childLeaf.valid ? __builtin_popcountll(childLeaf.pos.occupancyAll) : 0;
                    rootResult.evalSideToMove = childLeaf.valid ? childLeaf.pos.state.sideToMove : WHITE;
                    rootResult.evalInCheck = childLeaf.inCheck;
                    rootResult.evalIsTerminal = childLeaf.terminal;
                    if (childLeaf.valid) rootResult.evalFen = positionToFEN(childLeaf.pos);
                }
                iterationRootResults.push_back(std::move(rootResult));
            }
            if (score > bestScore) {
                bestScore = score;
                bestMove = move;
                bestMoveLeaf = childLeaf;
                bestPv[0] = move;
                bestPvLength = 1;
                for (int j = 0; j < pvLength[1] && j + 1 < MAX_SEARCH_DEPTH; j++) {
                    bestPv[j + 1] = pvTable[1][j];
                    bestPvLength = j + 2;
                }
            }
            if (score > alpha) alpha = score;
            if (prefixMove) prefixMoveCount++;
        }

        result.nodes += iterationNodes;
        addSearchStats(result.stats, iterationStats);
        result.completed = !interrupted;
        if (interrupted && searchTrace != nullptr) {
            searchTrace->stopReason = activeSearch->stopReason.load(std::memory_order_relaxed);
            searchTrace->interruptedDepth = depth;
            searchTrace->completedRootMoves = rootIndex;
            searchTrace->interruptedMove = iterationMoves[rootIndex];
            if (rootIndex > 0) {
                searchTrace->partialMove = bestMove;
                searchTrace->partialScore = bestScore;
            }
        }
        // The move at rootIndex is discarded on stop, including any scout
        // result that still needed a wider re-search.
        if (interrupted && (!usePartialRootResult || rootIndex == 0)) break;

        result.bestMove = bestMove;
        for (int i = 0; i < bestPvLength; i++) result.pv[i] = bestPv[i];
        result.pvLength = bestPvLength;
        result.score = bestScore;
        result.depth = depth;
        result.scoreIsLowerBound = interrupted;
        result.elapsedMs = std::chrono::duration_cast<std::chrono::milliseconds>(
                               std::chrono::steady_clock::now() - startTime)
                               .count();
        if (collectBestMoveLeaf) setBestMoveEval(result, bestMoveLeaf);
        else clearBestMoveEval(result);
        if (interrupted) {
            if (limits.infoCallback != nullptr) limits.infoCallback(result, limits.infoUserData);
            break;
        }

        preferredMove = bestMove;
        result.completedNodes = result.nodes;
        if (searchTrace != nullptr) {
            searchTrace->completedDepth = depth;
            searchTrace->completedMove = bestMove;
            searchTrace->completedScore = bestScore;
        }
        result.rootMoveResults = std::move(iterationRootResults);

        // Restricted minimax values cannot serve as unrestricted TT scores.
        const bool restrictedScore = restricted >= 0 && dtzRoot;
        if (!rootCandidatesReduced && !restrictedScore)
            storeTT(searchTTKey(pos), depth, 0, bestScore, TT_EXACT, bestMove);

        if (limits.futilityMarginSiteResult != nullptr && depth == maxDepth) {
            FutilityMarginSiteResult& trace = *limits.futilityMarginSiteResult;
            trace.completed = true;
            trace.hasPrefix = prefixSnapshotTaken;
            trace.prefixMove = prefixBestMove;
            trace.prefixScore = prefixScore;
            trace.prefixMoveCount = prefixMoveCount;
            if (prefixSnapshotTaken && isQuietMove(pos, bestMove) && bestScore > prefixScore) {
                UndoState undoState;
                doMove(pos, bestMove, undoState);
                trace.quietGivesCheck = inCheck(pos, pos.state.sideToMove);
                undo(pos, bestMove, undoState);
                if (!trace.quietGivesCheck) {
                    trace.hasUsefulQuiet = true;
                    trace.quietMove = bestMove;
                    trace.quietScore = bestScore;
                }
            }
        }

        if (limits.infoCallback != nullptr) limits.infoCallback(result, limits.infoUserData);
    }

    if (limits.sampleCallback != nullptr &&
        result.completed &&
        result.depth >= limits.minSampleDepth &&
        result.bestMoveHasEval) {
        SearchSample sample{rootFen, result.bestMoveEvalFen, result.depth, result.bestMoveEvalScore};
        limits.sampleCallback(sample, limits.sampleUserData);
    }

    result.totalElapsedMs = std::chrono::duration_cast<std::chrono::milliseconds>(
                                std::chrono::steady_clock::now() - startTime)
                                .count();

    return result;
}

bool setSearchHashSize(int mib, std::string& error) {
    error.clear();
    if (mib < MIN_HASH_MIB || mib > MAX_HASH_MIB) {
        error = "invalid Hash value";
        return false;
    }
    const std::size_t entries = static_cast<std::size_t>(mib) * MIB_BYTES / sizeof(TTEntry);
    if (entries == activeSearch->ttEntries) return true;
    try {
        std::vector<TTEntry> replacement(entries);
        activeSearch->tt.swap(replacement);
    } catch (const std::bad_alloc&) {
        error = "could not allocate requested Hash size";
        return false;
    }
    activeSearch->ttEntries = entries;
    activeSearch->ttMask = ttIndexMask(entries);
    activeSearch->ttGeneration = 0;
    activeSearch->isolatedTtGeneration = 0;
    clearSearchHeuristics();
    return true;
}

void clearSearchCaches() {
    activeSearch->tt.clear();
    activeSearch->ttGeneration = 0;
    activeSearch->isolatedTtGeneration = 0;
    clearSearchHeuristics();
}

void requestSearchStop() {
    recordSearchStop(activeSearch->stopReason, SearchStopReason::Requested);
}

void resetDrawHistory(const Position& pos) {
    activeSearch->drawHistory[0] = pos.state.hashKey;
    activeSearch->lastIrreversible = 0;
    activeSearch->lastReal = 0;
    activeSearch->lastValid = 0;
    activeSearch->drawHistoryInitialized = true;
}

void recordRealMoveForDrawHistory(const Position& before, const Move& move, const Position& after) {
    if (!activeSearch->drawHistoryInitialized || activeSearch->drawHistory[activeSearch->lastReal] != before.state.hashKey) resetDrawHistory(before);
    HistoryMoveInfo moveInfo = historyMoveInfo(before, move);
    appendDrawHistory(after.state.hashKey, moveIsIrreversible(moveInfo, packCastling(after)), true);
}

DrawHistoryState getDrawHistoryState() {
    return {activeSearch->lastIrreversible, activeSearch->lastReal, activeSearch->lastValid};
}

bool isDrawByFiftyMove(const Position& pos) {
    return pos.state.halfMove >= 100;
}

bool isDrawByRepetition(const Position& pos) {
    return hasRepetition(pos, 2);
}

SearchContext::SearchContext() : impl_(new Impl) {}
SearchContext::~SearchContext() = default;
void SearchContext::clearForNewGame() { impl_.reset(new Impl); }
void SearchContext::requestStop() { recordSearchStop(impl_->stopReason, SearchStopReason::Requested); }
SearchResult searchBestMove(SearchContext& context, Position& pos, const SearchLimits& limits) {
    SearchBinding binding(context.impl_.get());
    return searchBestMove(pos, limits);
}
void resetDrawHistory(SearchContext& context, const Position& pos) {
    SearchBinding binding(context.impl_.get());
    resetDrawHistory(pos);
}
void recordRealMoveForDrawHistory(SearchContext& context, const Position& before, const Move& move, const Position& after) {
    SearchBinding binding(context.impl_.get());
    recordRealMoveForDrawHistory(before, move, after);
}
