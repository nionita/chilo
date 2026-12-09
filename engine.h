#ifndef ENGINE_H
#define ENGINE_H

#include <array>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <new>
#include <memory>
#include <string>
#include <vector>

#include "chess_position.h"
#include "chess_tables.h"

// Shared immutable mappings. Configure only with all searches stopped.
struct SyzygyConfig { std::string path; int probeLimit = 4; };
struct SyzygyFile { std::string name; uint64_t bytes; std::string sha256; };
enum class SyzygyWdl { Unavailable, Loss, BlessedLoss, Draw, CursedWin, Win };
enum class SyzygyRootStatus { Disabled, Terminal, Analysis, Unavailable, Incomplete, ClockBoundary, Ranked };
enum class SyzygyRootOutcome { Theoretical, Mate, Stalemate, FiftyMove, Repetition };
enum class SyzygyInteriorMode { Unreported, Nnue, LegacyWdl };
struct SyzygyRootMove {
    Move move{};
    SyzygyWdl theoretical = SyzygyWdl::Unavailable;
    int outcome = 0;
    SyzygyRootOutcome source = SyzygyRootOutcome::Theoretical;
    bool admitted = false;
    int distance = 0;
};
struct SyzygyRootResult {
    SyzygyRootStatus status = SyzygyRootStatus::Disabled;
    int legalMoves = 0;
    int allowedMoves = 0;
    int admittedMoves = 0;
    int selectedOutcome = 0;
    SyzygyInteriorMode interiorMode = SyzygyInteriorMode::Unreported;
    std::vector<SyzygyRootMove> moves;
};
bool configureSyzygy(const SyzygyConfig&, std::string& error);
bool syzygyAvailable();
uint64_t syzygyGeneration();
int syzygyLargest();
bool syzygyEligible(const Position&);
bool syzygyRootEligible(const Position&);
SyzygyWdl probeSyzygyWdl(const Position&);
SyzygyRootStatus rankSyzygyRootDtz(const Position&, const Move* legal, int count,
                                  SyzygyWdl* ranks, int* distances);
// Call only after checking for Unavailable; middle categories are rule-50 draws.
int syzygyOutcome(SyzygyWdl);
std::vector<SyzygyFile> syzygyFiles(bool includeDtz = false);
constexpr int SEARCH_TB_SCORE = 28000;

constexpr int MAX_SEARCH_DEPTH = 64;
constexpr int MAX_FUTILITY_DEPTH = 7;
constexpr int MAX_REVERSE_FUTILITY_DEPTH = 10;
constexpr int DEFAULT_REVERSE_FUTILITY_DEPTH = 3;
constexpr int REVERSE_FUTILITY_MARGIN_PER_DEPTH = 150;
constexpr int MAX_DRAW_HISTORY = 600;
constexpr int SEARCH_MATE_SCORE = 29000;
constexpr int SEARCH_MATE_THRESHOLD = SEARCH_MATE_SCORE - MAX_SEARCH_DEPTH;

inline bool isMateScore(int score) {
    return score >= SEARCH_MATE_THRESHOLD || score <= -SEARCH_MATE_THRESHOLD;
}

inline int mateDistancePlies(int score) {
    return score > 0 ? SEARCH_MATE_SCORE - score : SEARCH_MATE_SCORE + score;
}

inline int mateDistanceMoves(int score) {
    int plies = mateDistancePlies(score);
    return score > 0 ? (plies + 1) / 2 : plies / 2;
}

bool attacked(const Position& pos, int sq, Color att);
bool inCheck(const Position& pos, Color col);

int genMoves(const Position& pos, Move* moves);
int genNoisyMoves(const Position& pos, Move* moves);
int genLegalMoves(const Position& pos, Move* moves);
int genLegalNoisyMoves(const Position& pos, Move* moves);
bool hasAnyLegalMove(const Position& pos);
bool isCheckmate(const Position& pos);
bool isStalemate(const Position& pos);

bool parseUCIMove(const Position& pos, const std::string& uci, Move& outMove);
bool applyUCIMove(Position& pos, const std::string& uci);

void doMove(Position& pos, const Move& mv, UndoState& undo);
void undo(Position& pos, const Move& mv, const UndoState& undo);

struct DrawHistoryState {
    int lastIrreversible;
    int lastReal;
    int lastValid;
};

void resetDrawHistory(const Position& pos);
void recordRealMoveForDrawHistory(const Position& before, const Move& move, const Position& after);
DrawHistoryState getDrawHistoryState();
bool isDrawByFiftyMove(const Position& pos);
bool isDrawByRepetition(const Position& pos);

int evaluate(const Position& pos);

template <typename T, std::size_t Alignment>
struct AlignedAllocator {
    using value_type = T;

    AlignedAllocator() noexcept = default;

    template <typename U>
    AlignedAllocator(const AlignedAllocator<U, Alignment>&) noexcept {}

    [[nodiscard]] T* allocate(std::size_t count) {
        if (count > std::numeric_limits<std::size_t>::max() / sizeof(T)) throw std::bad_array_new_length();
        return static_cast<T*>(::operator new(count * sizeof(T), std::align_val_t(Alignment)));
    }

    void deallocate(T* ptr, std::size_t) noexcept {
        ::operator delete(ptr, std::align_val_t(Alignment));
    }

    template <typename U>
    struct rebind {
        using other = AlignedAllocator<U, Alignment>;
    };
};

template <typename T, typename U, std::size_t Alignment>
bool operator==(const AlignedAllocator<T, Alignment>&, const AlignedAllocator<U, Alignment>&) noexcept {
    return true;
}

template <typename T, typename U, std::size_t Alignment>
bool operator!=(const AlignedAllocator<T, Alignment>&, const AlignedAllocator<U, Alignment>&) noexcept {
    return false;
}

struct NnueAccumulator {
    uint64_t generation = 0;
    int hiddenSize = 0;
    bool valid = false;
    std::vector<int32_t, AlignedAllocator<int32_t, 32>> values;
};

struct NnueFeatureDelta {
    Piece piece = EMPTY;
    uint8_t square = 0;
    int8_t sign = 0;
};

struct NnueMoveDelta {
    uint8_t count = 0;
    NnueFeatureDelta changes[4];
};

void initNnueAccumulator(const Position& pos, NnueAccumulator& acc);
NnueMoveDelta makeNnueMoveDelta(const Position& pos, const Move& move);
void applyNnueDelta(NnueAccumulator& acc, const NnueMoveDelta& delta);
void undoNnueDelta(NnueAccumulator& acc, const NnueMoveDelta& delta);
void applyNnueMove(const Position& pos, const Move& move, NnueAccumulator& acc);
void undoNnueMove(const Position& pos, const Move& move, NnueAccumulator& acc);
int evaluateWithAccumulator(const Position& pos, const NnueAccumulator& acc);

std::array<int, 5> searchPieceValues();
int staticExchangeEval(const Position& pos, const Move& move);

enum class MoveOrderingMode {
    Normal,
    Quiescence,
};

struct MoveOrderingEntry {
    Move move;
    Piece movingPiece;
    Piece capturedPiece;
    int see;
    int mvvLvaScore;
    int orderScore;
    bool capture;
    bool promotion;
    bool filteredByQsSee;
};

std::vector<MoveOrderingEntry> collectMoveOrderingDiagnostics(
    const Position& pos,
    MoveOrderingMode mode,
    const Move* preferredMove = nullptr,
    int ply = 0);

bool loadNnueWeightsFile(const std::string& path, std::string& error);

struct SearchResult;
struct SearchLimits;

// Independent player state. Explicit contexts are for sequential searches;
// immutable evaluator weights are shared. Existing APIs use the default context.
class SearchContext {
public:
    struct Impl;
    SearchContext();
    ~SearchContext();
    SearchContext(const SearchContext&) = delete;
    SearchContext& operator=(const SearchContext&) = delete;
    void clearForNewGame();
    void requestStop();
private:
    std::unique_ptr<Impl> impl_;
    friend SearchResult searchBestMove(SearchContext&, Position&, const SearchLimits&);
    friend void resetDrawHistory(SearchContext&, const Position&);
    friend void recordRealMoveForDrawHistory(SearchContext&, const Position&, const Move&, const Position&);
};

SearchResult searchBestMove(SearchContext&, Position&, const SearchLimits&);
void resetDrawHistory(SearchContext&, const Position&);
void recordRealMoveForDrawHistory(SearchContext&, const Position&, const Move&, const Position&);
using SearchInfoCallback = void (*)(const SearchResult&, void*);

#ifdef CHILO_FUTILITY_SITE_COLLECT
using FutilitySiteCallback = void (*)(const std::string& fen, void* userData);
#endif

struct SearchSample {
    std::string rootFen;
    std::string evalFen;
    int depth;
    int score;
};

using SearchSampleCallback = void (*)(const SearchSample&, void*);

struct RootMoveResult {
    Move move;
    int score;
    int evalScore;
    int evalPieceCount;
    Color evalSideToMove;
    bool hasEval;
    bool evalInCheck;
    bool evalIsTerminal;
    std::string evalFen;
};

#ifndef CHILO_FUTILITY_MAX_DEPTH
#define CHILO_FUTILITY_MAX_DEPTH 5
#endif

#ifndef CHILO_FUTILITY_MARGINS
#define CHILO_FUTILITY_MARGINS 0, 0, 40, 158, 488, 754, 0, 0
#endif

#ifndef CHILO_RFP_ENABLED
#define CHILO_RFP_ENABLED 0
#endif
#ifndef CHILO_RFP_TT_NONLINEAR
#define CHILO_RFP_TT_NONLINEAR 0
#endif
#ifndef CHILO_RFP_MAX_DEPTH
#if CHILO_RFP_TT_NONLINEAR
#define CHILO_RFP_MAX_DEPTH 10
#else
#define CHILO_RFP_MAX_DEPTH 3
#endif
#endif
#ifndef CHILO_RFP_MARGIN_PER_DEPTH
#define CHILO_RFP_MARGIN_PER_DEPTH 150
#endif

static_assert(CHILO_RFP_ENABLED == 0 || CHILO_RFP_ENABLED == 1,
              "CHILO_RFP_ENABLED must be 0 or 1");
static_assert(CHILO_RFP_TT_NONLINEAR == 0 || CHILO_RFP_TT_NONLINEAR == 1,
              "CHILO_RFP_TT_NONLINEAR must be 0 or 1");
static_assert(CHILO_RFP_MAX_DEPTH >= 1 && CHILO_RFP_MAX_DEPTH <= MAX_REVERSE_FUTILITY_DEPTH,
              "CHILO_RFP_MAX_DEPTH must be between 1 and MAX_REVERSE_FUTILITY_DEPTH");
static_assert(CHILO_RFP_MARGIN_PER_DEPTH >= 0 && CHILO_RFP_MARGIN_PER_DEPTH <= 1000000,
              "CHILO_RFP_MARGIN_PER_DEPTH must be between 0 and 1000000");

static_assert(CHILO_FUTILITY_MAX_DEPTH >= 0 && CHILO_FUTILITY_MAX_DEPTH <= MAX_FUTILITY_DEPTH,
              "CHILO_FUTILITY_MAX_DEPTH must be between 0 and MAX_FUTILITY_DEPTH");

enum class ReverseFutilityMarginModel { Linear, TTNonlinear };

int genLegalQsMoves(const Position&, Move*, bool inCheck);

inline constexpr const char* CHECK_EXTENSION_POLICY = "nonnegative_see";

#ifndef CHILO_LMR_DEPTH_COEFFICIENT
#define CHILO_LMR_DEPTH_COEFFICIENT 0.40
#endif
#ifndef CHILO_LMR_DEPTH_ANCHOR
#define CHILO_LMR_DEPTH_ANCHOR 5.0
#endif

struct LmrDepthScaling {
    double coefficient = 0.0;
    double anchor = 8.0;
};

struct SearchParameters {
    bool rule50EvalDamping = false;
    int futilityMaxDepth = CHILO_FUTILITY_MAX_DEPTH;
    std::array<int, MAX_FUTILITY_DEPTH + 1> futilityMargins = {CHILO_FUTILITY_MARGINS};
    bool reverseFutilityEnabled = CHILO_RFP_ENABLED != 0;
    int reverseFutilityMaxDepth = CHILO_RFP_MAX_DEPTH;
    int reverseFutilityMarginPerDepth = CHILO_RFP_MARGIN_PER_DEPTH;
    ReverseFutilityMarginModel reverseFutilityMarginModel = CHILO_RFP_TT_NONLINEAR
        ? ReverseFutilityMarginModel::TTNonlinear : ReverseFutilityMarginModel::Linear;
    bool qsFrontierChecks = true;
    LmrDepthScaling lmrDepthScaling{CHILO_LMR_DEPTH_COEFFICIENT, CHILO_LMR_DEPTH_ANCHOR};
};

// Optional root-search trace used only by the empirical futility-margin
// analyzer.  The prefix is the current ordB non-quiet prefix: non-negative
// SEE captures plus every promotion.  It deliberately has no inherited TT,
// killer, history, or alpha context.
struct FutilityMarginSiteResult {
    bool completed = false;
    bool hasPrefix = false;
    Move prefixMove{};
    int prefixScore = 0;
    int prefixMoveCount = 0;
    bool hasUsefulQuiet = false;
    Move quietMove{};
    int quietScore = 0;
    bool quietGivesCheck = false;
};

enum class SearchStopReason : uint8_t { None, DepthLimit, Deadline, NodeLimit, Requested, Terminal, InvalidRootMove };

struct SearchTrace {
    SearchStopReason stopReason = SearchStopReason::DepthLimit;
    int completedDepth = 0;
    Move completedMove{};
    int completedScore = 0;
    int interruptedDepth = 0;
    int completedRootMoves = 0;
    Move interruptedMove{};
    Move partialMove{};
    int partialScore = 0;
};

struct SearchLimits {
    int depth;
    int movetimeMs;
    SearchInfoCallback infoCallback;
    void* infoUserData;
    bool collectRootMoveResults = false;
    // Collect final-completed-iteration root scores with full windows, without
    // constructing the leaf-detail payload needed by self-play collection.
    bool collectRootMoveScores = false;
    bool collectBestMoveLeaf = false;
    int minSampleDepth = 0;
    SearchSampleCallback sampleCallback = nullptr;
    void* sampleUserData = nullptr;
    uint64_t nodeLimit = 0;
    SearchParameters parameters{};
    bool isolateTranspositionTable = false;
    bool useSyzygy = false;
    // Preserve the collector's WDL bounds and clock-sensitive TT.
    bool syzygyWdlOnly = false;
    // Run the ordinary root PVS with no preferred root move and retain the
    // final target-depth prefix/quiet telemetry in this caller-owned object.
    // This is an analysis-only hook; ordinary searches leave it null.
    FutilityMarginSiteResult* futilityMarginSiteResult = nullptr;
#ifdef CHILO_FUTILITY_SITE_COLLECT
    // Collector-only callback for a parent position that has reached a
    // structurally eligible futility candidate. This is intentionally before
    // the static-evaluation/alpha/margin condition, so collection is not tied
    // to a particular net evaluation or current futility profile.
    int futilitySiteMaxDepth = 0;
    int futilitySiteMinBeta = -SEARCH_MATE_SCORE;
    FutilitySiteCallback futilitySiteCallback = nullptr;
    void* futilitySiteUserData = nullptr;
#endif
    // Restrict the root to this one legal move. This preserves ordinary
    // iterative deepening while making the root search a full-window search.
    bool restrictRootMove = false;
    Move rootMove{};
    // Allow a stopped root iteration to supply a lower-bound result.
    bool usePartialRootResult = false;
    // Optional caller-owned stop and root-iteration diagnostics.
    SearchTrace* trace = nullptr;
};

struct TTProbeStats {
    uint64_t probes = 0;
    uint64_t hits = 0; // Accepted key match, even if the depth or bound cannot cut off.
};

struct SearchStats {
    TTProbeStats tt;   // Positive-depth alpha-beta probes.
    TTProbeStats qsTt; // Non-PV probes at the QS horizon.
    uint64_t tbProbes = 0, tbHits = 0, tbCutoffs = 0;
    uint64_t lmrReductions = 0;
    uint64_t lmrDepthScaledScouts = 0;
    uint64_t lmrResearches = 0;
    uint64_t lmrInCheckReductions = 0;
    uint64_t lmrPvReductions = 0;
    uint64_t lmrPvResearches = 0;
    uint64_t lmrPassedPawnReductions = 0;
    uint64_t lmrPassedPawnResearches = 0;
    uint64_t lmrPvClipLimitedMoves = 0;
    uint64_t qnodes = 0;
    uint64_t qcheckNodes = 0;
    uint64_t qnormalNodes = 0;
    uint64_t qMovesGenerated = 0;
    uint64_t qUnderpromotionsOmitted = 0;
    uint64_t qSeeSkipped = 0;
    uint64_t qDeltaSkipped = 0;
    uint64_t qMovesSearched = 0;
    uint64_t qStandPatCutoffs = 0;
    uint64_t qFrontierChecksGenerated = 0;
    uint64_t qFrontierChecksSearched = 0;
    uint64_t checkExtensions = 0;
    uint64_t qCutoffs[4] = {};
    uint64_t nonPvCutoffs[4] = {};
    uint64_t nonPvTtCutoffs = 0;
    uint64_t nonPvCaptureCutoffs = 0;
    uint64_t nonPvKillerCutoffs = 0;
    uint64_t nonPvQuietCutoffs = 0;
    uint64_t nonPvPromotionCutoffs = 0;
    uint64_t nonPvOtherCutoffs = 0;
    uint64_t nullMoveTries = 0;
    uint64_t nullMoveCutoffs = 0;
    uint64_t nullMoveTriesD2 = 0;
    uint64_t nullMoveCutoffsD2 = 0;
    uint64_t nullMoveTriesD3 = 0;
    uint64_t nullMoveCutoffsD3 = 0;
    uint64_t nullMoveTriesD4p = 0;
    uint64_t nullMoveCutoffsD4p = 0;
    std::array<uint64_t, MAX_FUTILITY_DEPTH + 1> futilityPrunes{};
    std::array<uint64_t, MAX_FUTILITY_DEPTH + 1> futilityPrunesInCheck{};
    // Eligible non-mate static evaluations before the RFP margin test.
    std::array<uint64_t, MAX_REVERSE_FUTILITY_DEPTH + 1> reverseFutilityTries{};
    std::array<uint64_t, MAX_REVERSE_FUTILITY_DEPTH + 1> reverseFutilityTTHits{};
    std::array<uint64_t, MAX_REVERSE_FUTILITY_DEPTH + 1> reverseFutilityCutoffs{};
};

struct SearchResult {
    Move bestMove;
    Move pv[MAX_SEARCH_DEPTH];
    int pvLength;
    int score;
    int depth;
    uint64_t nodes;
    uint64_t completedNodes;
    SearchStats stats;
    uint64_t elapsedMs;
    uint64_t totalElapsedMs;
    bool completed;
    bool hasMove;
    int bestMoveEvalScore;
    Color bestMoveEvalSideToMove;
    bool bestMoveHasEval;
    bool bestMoveEvalInCheck;
    bool bestMoveEvalIsTerminal;
    int bestMoveEvalPieceCount;
    std::string bestMoveEvalFen;
    std::vector<RootMoveResult> rootMoveResults;
    SyzygyRootResult syzygyRoot;
    // When set, depth and PV describe the partial result. completedNodes
    // still marks the last fully completed iteration.
    bool scoreIsLowerBound = false;
};

SearchResult searchBestMove(Position& pos, const SearchLimits& limits);
inline constexpr int MIN_HASH_MIB = 1;
inline constexpr int DEFAULT_HASH_MIB = 24;
inline constexpr int MAX_HASH_MIB = 1024;
// Call only after the default-context search has stopped. Preserves draw history.
bool setSearchHashSize(int mib, std::string& error);
void clearSearchCaches();
void requestSearchStop();

uint64_t perft(Position& pos, int d);
uint64_t perftDivide(Position& pos, int d);

#endif
