#include "engine.h"
#include "search_lmr.h"
#include "search_nmp.h"

#include <atomic>
#include <charconv>
#include <chrono>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <limits>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <utility>
#include <vector>

namespace {

const char* STARTPOS_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

#ifndef CHILO_VERSION_OVERRIDE
#define CHILO_VERSION_OVERRIDE 0.8.0
#endif

#define CHILO_STRINGIFY_INNER(value) #value
#define CHILO_STRINGIFY(value) CHILO_STRINGIFY_INNER(value)

const char* CHILO_VERSION = CHILO_STRINGIFY(CHILO_VERSION_OVERRIDE)
#if defined(CHILO_AVX2)
    " avx2"
#endif
;

std::mutex g_uciOutputMutex;

struct GoCommandOptions {
    int depth = 0;
    int movetimeMs = 0;
    int wtimeMs = 0;
    int btimeMs = 0;
    int wincMs = 0;
    int bincMs = 0;
    int movesToGo = 0;
    uint64_t nodes = 0;
    bool hasDepth = false;
    bool hasMovetime = false;
    bool hasWtime = false;
    bool hasBtime = false;
    bool hasNodes = false;
};

std::vector<std::string> tokenize(const std::string& line) {
    std::vector<std::string> tokens;
    std::istringstream iss(line);
    std::string token;
    while (iss >> token) tokens.push_back(token);
    return tokens;
}

std::filesystem::path sidecarWeightsPath(const char* argv0) {
    std::filesystem::path executablePath = std::filesystem::absolute(std::filesystem::path(argv0));
    return executablePath.parent_path() / (executablePath.stem().string() + ".bin");
}

bool loadStartupWeights(const std::string* explicitWeightsPath, const std::filesystem::path& sidecarPath) {
    std::string error;
    if (explicitWeightsPath != nullptr) {
        if (!loadNnueWeightsFile(*explicitWeightsPath, error)) {
            std::cerr << "fatal: failed to load NNUE weights from " << *explicitWeightsPath << ": " << error << "\n";
            return false;
        }
        std::cerr << "info string loaded NNUE weights from " << *explicitWeightsPath << "\n";
        return true;
    }

    std::error_code existsError;
    if (std::filesystem::exists(sidecarPath, existsError) && !existsError) {
        if (!loadNnueWeightsFile(sidecarPath.string(), error)) {
            std::cerr << "info string failed to load sidecar NNUE weights from " << sidecarPath
                      << ": " << error << "; using built-in weights\n";
            return true;
        }
        std::cerr << "info string loaded sidecar NNUE weights from " << sidecarPath << "\n";
    }
    return true;
}

std::string bestMoveString(const SearchResult& result) {
    return result.hasMove ? moveToUCI(result.bestMove) : "0000";
}

void printSyzygyRootInfo(const SearchResult& result) {
    const auto& root = result.syzygyRoot;
    if (root.status == SyzygyRootStatus::Disabled) return;
    const char* status = "unavailable";
    switch (root.status) {
        case SyzygyRootStatus::Disabled: return;
        case SyzygyRootStatus::Terminal: status = "terminal"; break;
        case SyzygyRootStatus::Analysis: status = "analysis"; break;
        case SyzygyRootStatus::Unavailable: break;
        case SyzygyRootStatus::Incomplete: status = "incomplete"; break;
        case SyzygyRootStatus::ClockBoundary: status = "clock_boundary"; break;
        case SyzygyRootStatus::Ranked: status = "ranked"; break;
    }
    std::cout << "info string syzygyroot " << status << " legal " << root.legalMoves
              << " allowed " << root.allowedMoves << " admitted " << root.admittedMoves;
    if (root.status == SyzygyRootStatus::Ranked)
        std::cout << " selected " << root.selectedOutcome;
    if (root.interiorMode != SyzygyInteriorMode::Unreported)
        std::cout << " interior_wdl " << (root.interiorMode == SyzygyInteriorMode::LegacyWdl);
    std::cout << '\n';
    static constexpr const char* wdl[] = {"unavailable", "loss", "blessed_loss", "draw", "cursed_win", "win"};
    static constexpr const char* source[] = {"theoretical", "mate", "stalemate", "fifty_move", "repetition"};
    for (const auto& row : root.moves) {
        std::cout << "info string syzygyrootmove " << moveToUCI(row.move)
                  << " table " << wdl[static_cast<int>(row.theoretical)]
                  << " outcome " << row.outcome << " source "
                  << (row.source == SyzygyRootOutcome::Theoretical
                        ? "dtz" : source[static_cast<int>(row.source)])
                  << " admitted " << row.admitted;
        std::cout << " dtz " << row.distance;
        std::cout << '\n';
    }
}

void printUCIScore(int score, char separator = ' ') {
    if (isMateScore(score)) {
        int mateMoves = mateDistanceMoves(score);
        std::cout << "mate" << separator << (score > 0 ? mateMoves : -mateMoves);
        return;
    }
    std::cout << "cp" << separator << score;
}

const char* searchStopReasonName(SearchStopReason reason) {
    switch (reason) {
        case SearchStopReason::DepthLimit: return "depth_limit";
        case SearchStopReason::Deadline: return "deadline";
        case SearchStopReason::NodeLimit: return "node_limit";
        case SearchStopReason::Requested: return "requested";
        case SearchStopReason::Terminal: return "terminal";
        case SearchStopReason::InvalidRootMove: return "invalid_root_move";
        case SearchStopReason::None: return "none";
    }
    return "none";
}

void printSearchTrace(const SearchTrace& trace, const SearchResult& result, bool partialMode) {
    const bool completed = trace.completedDepth > 0;
    const bool interrupted = trace.interruptedDepth > 0;
    const bool hasPartialMove = trace.completedRootMoves > 0;
    std::cout << "info string search_trace v=1 stop=" << searchStopReasonName(trace.stopReason)
              << " elapsed_ms=" << result.totalElapsedMs << " nodes=" << result.nodes
              << " completed_depth=" << (completed ? std::to_string(trace.completedDepth) : "none")
              << " completed_move=" << (completed ? moveToUCI(trace.completedMove) : "none")
              << " completed_score=";
    if (completed) printUCIScore(trace.completedScore, ':');
    else std::cout << "none";
    std::cout << " completed_nodes=" << result.completedNodes
              << " interrupted_depth=" << (interrupted ? std::to_string(trace.interruptedDepth) : "none")
              << " completed_root_moves=" << trace.completedRootMoves
              << " interrupted_move=" << (interrupted ? moveToUCI(trace.interruptedMove) : "none")
              << " partial_move=" << (hasPartialMove ? moveToUCI(trace.partialMove) : "none")
              << " partial_score=";
    if (hasPartialMove) printUCIScore(trace.partialScore, ':');
    else std::cout << "none";
    std::cout << " partial_bound=" << (hasPartialMove ? "lowerbound" : "none")
              << " partial_mode=" << (partialMode ? "true" : "false")
              << " selected_move=" << (result.hasMove ? moveToUCI(result.bestMove) : "none")
              << " selected_partial=" << (result.scoreIsLowerBound ? "true" : "false") << '\n';
}

void printSearchInfo(const SearchResult& result, void*) {
    uint64_t nps = result.elapsedMs > 0 ? (result.nodes * 1000) / result.elapsedMs : 0;
    std::lock_guard<std::mutex> lock(g_uciOutputMutex);
    std::cout << "info depth " << result.depth
              << " score ";
    printUCIScore(result.score);
    if (result.scoreIsLowerBound) std::cout << " lowerbound";
    std::cout << " nodes " << result.nodes
              << " tbhits " << result.stats.tbHits
              << " tbprobes " << result.stats.tbProbes
              << " tbcutoffs " << result.stats.tbCutoffs
              << " ttprobes " << result.stats.tt.probes + result.stats.qsTt.probes
              << " tthits " << result.stats.tt.hits + result.stats.qsTt.hits
              << " qttprobes " << result.stats.qsTt.probes
              << " qtthits " << result.stats.qsTt.hits;
    std::cout << " time " << result.elapsedMs
              << " nps " << nps
              << " qnodes " << result.stats.qnodes
              << " qcheck " << result.stats.qcheckNodes
              << " qnormal " << result.stats.qnormalNodes
              << " q_underpromotions_omitted " << result.stats.qUnderpromotionsOmitted
              << " qgen " << result.stats.qMovesGenerated
              << " qsee_skip " << result.stats.qSeeSkipped
              << " qdelta_skip " << result.stats.qDeltaSkipped
              << " qsearched " << result.stats.qMovesSearched
              << " qstandpat_cut " << result.stats.qStandPatCutoffs
              << " qfront_checks " << result.stats.qFrontierChecksGenerated
              << " qfront_searched " << result.stats.qFrontierChecksSearched
              << " check_extensions " << result.stats.checkExtensions
              << " qcut1 " << result.stats.qCutoffs[0]
              << " qcut2 " << result.stats.qCutoffs[1]
              << " qcut3 " << result.stats.qCutoffs[2]
              << " qcut4p " << result.stats.qCutoffs[3]
              << " cut1 " << result.stats.nonPvCutoffs[0]
              << " cut2 " << result.stats.nonPvCutoffs[1]
              << " cut3 " << result.stats.nonPvCutoffs[2]
              << " cut4p " << result.stats.nonPvCutoffs[3]
              << " cut_tt " << result.stats.nonPvTtCutoffs
              << " cut_cap " << result.stats.nonPvCaptureCutoffs
              << " cut_killer " << result.stats.nonPvKillerCutoffs
              << " cut_quiet " << result.stats.nonPvQuietCutoffs
              << " cut_promo " << result.stats.nonPvPromotionCutoffs
              << " cut_other " << result.stats.nonPvOtherCutoffs
              << " lmr_reductions " << result.stats.lmrReductions
              << " lmr_depth_scaled_scouts " << result.stats.lmrDepthScaledScouts
              << " lmr_researches " << result.stats.lmrResearches
              << " lmr_in_check " << result.stats.lmrInCheckReductions
              << " lmr_pv_reductions " << result.stats.lmrPvReductions
              << " lmr_pv_researches " << result.stats.lmrPvResearches
              << " lmr_passed_pawn_reductions " << result.stats.lmrPassedPawnReductions
              << " lmr_passed_pawn_researches " << result.stats.lmrPassedPawnResearches
              << " lmr_pv_clip_limited " << result.stats.lmrPvClipLimitedMoves
              << " null_try " << result.stats.nullMoveTries
              << " null_cut " << result.stats.nullMoveCutoffs
              << " null_try_d2 " << result.stats.nullMoveTriesD2
              << " null_cut_d2 " << result.stats.nullMoveCutoffsD2
              << " null_try_d3 " << result.stats.nullMoveTriesD3
              << " null_cut_d3 " << result.stats.nullMoveCutoffsD3
              << " null_try_d4p " << result.stats.nullMoveTriesD4p
              << " null_cut_d4p " << result.stats.nullMoveCutoffsD4p;
    for (int depth = 1; depth <= CHILO_RFP_MAX_DEPTH; ++depth) {
        std::cout << " rfp_try_d" << depth << ' ' << result.stats.reverseFutilityTries[depth]
                  << " rfp_cut_d" << depth << ' ' << result.stats.reverseFutilityCutoffs[depth];
    }
    if (result.pvLength > 0) {
        std::cout << " pv";
        for (int i = 0; i < result.pvLength; i++) std::cout << " " << moveToUCI(result.pv[i]);
    }
    std::cout << "\n";
    std::cout.flush();
}

bool applyPositionCommand(const std::vector<std::string>& tokens, Position& pos) {
    if (tokens.size() < 2) return false;

    Position basePos;
    std::size_t moveStart = tokens.size();
    if (tokens[1] == "startpos") {
        basePos = parseFEN(STARTPOS_FEN);
        moveStart = 2;
    } else if (tokens[1] == "fen") {
        if (tokens.size() < 8) return false;
        std::string fen;
        for (std::size_t i = 2; i < 8; i++) {
            if (!fen.empty()) fen += ' ';
            fen += tokens[i];
        }
        basePos = parseFEN(fen);
        moveStart = 8;
    } else {
        return false;
    }

    std::vector<Move> movesToApply;
    Position tempPos = basePos;
    if (moveStart < tokens.size()) {
        if (tokens[moveStart] != "moves") return false;
        for (std::size_t i = moveStart + 1; i < tokens.size(); i++) {
            Move move;
            if (!parseUCIMove(tempPos, tokens[i], move)) return false;
            UndoState undoState;
            doMove(tempPos, move, undoState);
            movesToApply.push_back(move);
        }
    }

    pos = basePos;
    resetDrawHistory(pos);
    for (const Move& move : movesToApply) {
        Position before = pos;
        UndoState undoState;
        doMove(pos, move, undoState);
        recordRealMoveForDrawHistory(before, move, pos);
    }

    return true;
}

bool parseIntToken(const std::vector<std::string>& tokens, std::size_t index, int& value) {
    if (index >= tokens.size()) return false;
    try {
        value = std::stoi(tokens[index]);
        return true;
    } catch (...) {
        return false;
    }
}

bool parseUint64Token(const std::vector<std::string>& tokens, std::size_t index, uint64_t& value) {
    if (index >= tokens.size() || tokens[index].empty() || tokens[index][0] == '-') return false;
    try {
        std::size_t consumed = 0;
        value = std::stoull(tokens[index], &consumed);
        return consumed == tokens[index].size();
    } catch (...) {
        return false;
    }
}

int computeClockBudgetMs(const Position& pos, const GoCommandOptions& options) {
    bool hasSideClock = pos.state.sideToMove == WHITE ? options.hasWtime : options.hasBtime;
    if (!hasSideClock) return 0;

    int remainingMs = pos.state.sideToMove == WHITE ? options.wtimeMs : options.btimeMs;
    int incrementMs = pos.state.sideToMove == WHITE ? options.wincMs : options.bincMs;
    if (incrementMs < 0) incrementMs = 0;

    int reserveMs = 50 + incrementMs / 2;
    int usableMs = remainingMs > reserveMs ? remainingMs - reserveMs : 1;
    int movesDivisor = options.movesToGo > 0 ? options.movesToGo : 25;

    int budgetMs = usableMs / movesDivisor + incrementMs / 2;
    if (budgetMs < 1) budgetMs = 1;
    if (budgetMs > usableMs) budgetMs = usableMs;
    return budgetMs;
}

SearchLimits parseGoCommand(const std::vector<std::string>& tokens, const Position& pos) {
    GoCommandOptions options;
    SearchLimits limits{0, 0, printSearchInfo, nullptr};
    for (std::size_t i = 1; i + 1 < tokens.size(); i++) {
        int value = 0;
        if (tokens[i] == "depth") {
            if (parseIntToken(tokens, i + 1, value)) {
                options.depth = value;
                options.hasDepth = true;
            }
            i++;
        } else if (tokens[i] == "movetime") {
            if (parseIntToken(tokens, i + 1, value)) {
                options.movetimeMs = value;
                options.hasMovetime = true;
            }
            i++;
        } else if (tokens[i] == "wtime") {
            if (parseIntToken(tokens, i + 1, value)) {
                options.wtimeMs = value;
                options.hasWtime = true;
            }
            i++;
        } else if (tokens[i] == "btime") {
            if (parseIntToken(tokens, i + 1, value)) {
                options.btimeMs = value;
                options.hasBtime = true;
            }
            i++;
        } else if (tokens[i] == "winc") {
            if (parseIntToken(tokens, i + 1, value)) options.wincMs = value;
            i++;
        } else if (tokens[i] == "binc") {
            if (parseIntToken(tokens, i + 1, value)) options.bincMs = value;
            i++;
        } else if (tokens[i] == "movestogo") {
            if (parseIntToken(tokens, i + 1, value) && value > 0) options.movesToGo = value;
            i++;
        } else if (tokens[i] == "nodes") {
            uint64_t nodeValue = 0;
            if (parseUint64Token(tokens, i + 1, nodeValue)) {
                options.nodes = nodeValue > 0 ? nodeValue : 1;
                options.hasNodes = true;
            }
            i++;
        }
    }

    if (options.hasDepth && options.depth > 0) limits.depth = options.depth;
    if (options.hasNodes) limits.nodeLimit = options.nodes;

    if (options.hasMovetime) {
        limits.movetimeMs = options.movetimeMs > 0 ? options.movetimeMs : 1;
    } else {
        int budgetMs = computeClockBudgetMs(pos, options);
        if (budgetMs > 0) limits.movetimeMs = budgetMs;
    }

    if (limits.depth <= 0 && limits.movetimeMs <= 0 && limits.nodeLimit == 0) limits.depth = 4;

    return limits;
}

}  // namespace

int main(int argc, char** argv) {
    std::string explicitWeightsPath;
    SearchParameters uciParameters{};
    constexpr bool defaultPartialRootResult = true;
    bool usePartialRootResult = defaultPartialRootResult;
    bool traceSearch = false;
    bool syncSearch =
#if defined(_WIN32)
        true;
#else
        false;
#endif
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--version" || arg == "-v") {
            std::cout << CHILO_VERSION << "\n";
            return 0;
        }
        if (arg == "--weights") {
            if (i + 1 >= argc) {
                std::cerr << "fatal: --weights requires a file path\n";
                return 1;
            }
            explicitWeightsPath = argv[++i];
        } else if (arg == "--qs-frontier-checks") {
            uciParameters.qsFrontierChecks = true;
        } else if (arg == "--no-qs-frontier-checks") {
            uciParameters.qsFrontierChecks = false;
        } else if (arg == "--check-extensions" || arg == "--no-check-extensions") {
            std::cerr << "fatal: " << arg << " is retired. Use the original binary for historical runs.\n";
            return 1;
        } else if (arg == "--lmr-depth-coefficient" || arg == "--lmr-depth-anchor") {
            auto& scaling = uciParameters.lmrDepthScaling;
            double& value = arg == "--lmr-depth-coefficient" ? scaling.coefficient : scaling.anchor;
            if (i + 1 >= argc) {
                std::cerr << "fatal: " << arg << " requires a number\n";
                return 1;
            }
            const std::string text = argv[++i];
            const char* end = text.data() + text.size();
            const auto parsed = std::from_chars(text.data(), end, value);
            if (parsed.ec != std::errc{} || parsed.ptr != end ||
                !chilo_search_detail::validLmrDepthScaling(scaling)) {
                std::cerr << "fatal: invalid value for " << arg << ": " << text << "\n";
                return 1;
            }
        } else if (arg == "--sync-search") {
            syncSearch = true;
        } else if (arg == "--async-search") {
            syncSearch = false;
        }
    }

    std::filesystem::path sidecarPath = sidecarWeightsPath(argv[0]);
    const std::string* explicitWeights = explicitWeightsPath.empty() ? nullptr : &explicitWeightsPath;
    if (!loadStartupWeights(explicitWeights, sidecarPath)) {
        return 1;
    }

    Position currentPos = parseFEN(STARTPOS_FEN);
    resetDrawHistory(currentPos);
    SyzygyConfig syzygyConfig;
    std::thread searchThread;
    std::atomic<bool> searchRunning{false};

    auto stopAndJoinSearch = [&]() {
        // Repeat until the worker has passed its startup stop-flag reset.
        while (searchRunning.load()) {
            requestSearchStop();
            std::this_thread::sleep_for(std::chrono::milliseconds(1));
        }
        if (searchThread.joinable()) searchThread.join();
        searchRunning.store(false);
    };

    auto joinCompletedSearch = [&]() {
        if (!searchRunning.load() && searchThread.joinable()) {
            searchThread.join();
        }
    };

    std::string line;
    while (std::getline(std::cin, line)) {
        std::vector<std::string> tokens = tokenize(line);
        if (tokens.empty()) continue;

        const std::string& command = tokens[0];
        if (command == "uci") {
            joinCompletedSearch();
            std::lock_guard<std::mutex> lock(g_uciOutputMutex);
            std::cout << "id name Chilo " << CHILO_VERSION << "\n";
            std::cout << "id author Nicu Ionita, Codex & Kilo\n";
            std::cout << "option name Hash type spin default " << DEFAULT_HASH_MIB
                      << " min " << MIN_HASH_MIB << " max " << MAX_HASH_MIB << "\n";
            std::cout << "option name Rule50EvalDamping type check default false\n";
            std::cout << "option name QSFrontierChecks type check default true\n";
            std::cout << "option name PartialRootResult type check default "
                      << (defaultPartialRootResult ? "true" : "false") << '\n';
            std::cout << "option name SearchTrace type check default false\n";
            std::cout << "option name SyzygyPath type string default <empty>\n";
            std::cout << "option name SyzygyProbeLimit type spin default " << SyzygyConfig{}.probeLimit
                      << " min 0 max 5\n";
            std::cout << "uciok\n";
            std::cout.flush();
        } else if (command == "isready") {
            joinCompletedSearch();
            std::lock_guard<std::mutex> lock(g_uciOutputMutex);
            std::cout << "readyok\n";
            std::cout.flush();
        } else if (command == "setoption") {
            if (tokens.size() >= 3 && tokens[1] == "name" &&
                (tokens[2] == "SyzygyPath" || tokens[2] == "SyzygyProbeLimit")) {
                stopAndJoinSearch();
                std::string error, value;
                bool valid = tokens.size() >= 4 && tokens[3] == "value";
                for (size_t i = 4; i < tokens.size(); ++i) { if (i > 4) value += " "; value += tokens[i]; }
                if (tokens[2] == "SyzygyPath") syzygyConfig.path = value == "<empty>" ? "" : value;
                else {
                    try { size_t end = 0; int limit = std::stoi(value, &end);
                        valid = valid && end == value.size() && limit >= 0 && limit <= 5;
                        if (valid) syzygyConfig.probeLimit = limit;
                    } catch (...) { valid = false; }
                }
                if (!valid) { configureSyzygy({}, error); error = "invalid Syzygy option value"; }
                else configureSyzygy(syzygyConfig, error);
                clearSearchCaches();
                std::lock_guard<std::mutex> lock(g_uciOutputMutex);
                std::cout << "info string " << (error.empty() ? "Syzygy WDL ready, largest " + std::to_string(syzygyLargest()) : error) << "\n" << std::flush;
                continue;
            }
            if (tokens.size() >= 3 && tokens[1] == "name" &&
                (tokens[2] == "PartialRootResult" || tokens[2] == "SearchTrace")) {
                if (tokens.size() == 5 && tokens[3] == "value" &&
                    (tokens[4] == "true" || tokens[4] == "false")) {
                    bool& option = tokens[2] == "SearchTrace" ? traceSearch : usePartialRootResult;
                    option = tokens[4] == "true";
                } else {
                    std::lock_guard<std::mutex> lock(g_uciOutputMutex);
                    std::cout << "info string invalid " << tokens[2] << " value\n" << std::flush;
                }
            } else if (tokens.size() >= 3 && tokens[1] == "name" && tokens[2] == "Hash") {
                std::string error = "invalid Hash value";
                if (tokens.size() == 5 && tokens[3] == "value") {
                    int mib = 0;
                    const auto& value = tokens[4];
                    const auto end = value.data() + value.size();
                    const auto parsed = std::from_chars(value.data(), end, mib);
                    if (parsed.ec == std::errc{} && parsed.ptr == end &&
                        mib >= MIN_HASH_MIB && mib <= MAX_HASH_MIB) {
                        stopAndJoinSearch();
                        if (setSearchHashSize(mib, error)) continue;
                    }
                }
                std::lock_guard<std::mutex> lock(g_uciOutputMutex);
                std::cout << "info string " << error << "\n" << std::flush;
            } else if (tokens.size() >= 3 && tokens[1] == "name" &&
                       (tokens[2] == "CheckExtensions" || tokens[2] == "CheckExtensionSEE" ||
                        tokens[2] == "LMRPVPolicy")) {
                std::lock_guard<std::mutex> lock(g_uciOutputMutex);
                std::cout << "info string invalid " << tokens[2] << " option is retired\n" << std::flush;
            } else if (tokens.size() >= 3 && tokens[1] == "name" &&
                       (tokens[2] == "Rule50EvalDamping" || tokens[2] == "QSFrontierChecks")) {
                SearchParameters selected = uciParameters;
                bool valid = tokens.size() == 5 && tokens[3] == "value";
                if (valid) {
                    valid = tokens[4] == "true" || tokens[4] == "false";
                    const bool enabled = tokens[4] == "true";
                    if (tokens[2] == "Rule50EvalDamping") selected.rule50EvalDamping = enabled;
                    else selected.qsFrontierChecks = enabled;
                }
                if (!valid) {
                    std::lock_guard<std::mutex> lock(g_uciOutputMutex);
                    std::cout << "info string invalid " << tokens[2] << " value\n" << std::flush;
                } else if (selected.rule50EvalDamping != uciParameters.rule50EvalDamping ||
                           selected.qsFrontierChecks != uciParameters.qsFrontierChecks) {
                    stopAndJoinSearch();
                    clearSearchCaches();
                    uciParameters = selected;
                }
            }
        } else if (command == "ucinewgame") {
            stopAndJoinSearch();
            currentPos = parseFEN(STARTPOS_FEN);
            resetDrawHistory(currentPos);
        } else if (command == "position") {
            stopAndJoinSearch();
            if (!applyPositionCommand(tokens, currentPos)) {
                std::cerr << "info string invalid position command\n";
                std::cerr.flush();
            }
        } else if (command == "go") {
            stopAndJoinSearch();
            SearchLimits limits = parseGoCommand(tokens, currentPos);
            limits.parameters = uciParameters;
            limits.usePartialRootResult = usePartialRootResult;
            limits.useSyzygy = syzygyAvailable();
            {
                std::lock_guard<std::mutex> lock(g_uciOutputMutex);
                std::cout << "info string piece_values";
                for (int value : searchPieceValues()) std::cout << ' ' << value;
                std::cout << '\n';
                std::cout << "info string NMP ";
                if constexpr (CHILO_NMP_GATED_DYNAMIC != 0) {
                    std::cout << "gated_dynamic eval_offset " << CHILO_NMP_EVAL_OFFSET
                              << " eval_depth_multiplier " << CHILO_NMP_EVAL_DEPTH_MULTIPLIER
                              << " reduction_base " << CHILO_NMP_REDUCTION_BASE
                              << " min_beta " << CHILO_NMP_MIN_BETA
                              << " reduction_depth_divisor " << CHILO_NMP_REDUCTION_DEPTH_DIVISOR
                              << " reduction_eval_divisor " << CHILO_NMP_REDUCTION_EVAL_DIVISOR << "\n";
                } else {
                    std::cout << "legacy\n";
                }
                std::cout << "info string checking qs_frontier_checks "
                          << (uciParameters.qsFrontierChecks ? "true" : "false")
                          << " check_extension_policy " << CHECK_EXTENSION_POLICY << '\n';
                std::cout << "info string LMR log_quiet passed_pawn_policy exclude_all"
                          << " rule50_eval_damping " << (uciParameters.rule50EvalDamping ? "true" : "false")
                          << " qs_promotions all"
                          << " pv_policy " << chilo_search_detail::LMR_PV_POLICY;
                const auto scaling = uciParameters.lmrDepthScaling;
                if (scaling.coefficient > 0.0) {
                    std::ostringstream settings;
                    settings << std::setprecision(std::numeric_limits<double>::max_digits10)
                             << " depth_coefficient " << scaling.coefficient
                             << " depth_anchor " << scaling.anchor;
                    std::cout << settings.str();
                }
                std::cout << '\n' << std::flush;
            }
            auto runSearch = [searchPos = currentPos, limits, traceSearch, &searchRunning](bool background) mutable {
                SearchTrace trace;
                if (traceSearch) limits.trace = &trace;
                SearchResult result = searchBestMove(searchPos, limits);
                if (background) searchRunning.store(false);
                std::lock_guard<std::mutex> lock(g_uciOutputMutex);
                printSyzygyRootInfo(result);
                if (traceSearch) printSearchTrace(trace, result, limits.usePartialRootResult);
                std::cout << "bestmove " << bestMoveString(result) << "\n";
                std::cout.flush();
            };
            if (syncSearch) {
                runSearch(false);
                continue;
            }
            searchRunning.store(true);
            searchThread = std::thread(std::move(runSearch), true);
        } else if (command == "stop") {
            stopAndJoinSearch();
        } else if (command == "quit") {
            stopAndJoinSearch();
            break;
        }
    }

    stopAndJoinSearch();
    return 0;
}
