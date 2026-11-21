#include "engine.h"
#include "third_party/json.hpp"
#include "selfplay_match.h"

#include <cctype>
#include <algorithm>
#include <cmath>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <random>
#include <sstream>
#include <string>
#include <vector>

#ifdef _WIN32
#include <process.h>
#else
#include <unistd.h>
#endif

namespace {

struct Options {
    SyzygyConfig syzygy;
    bool syzygyAdjudicate = false;
    bool rule50EvalDamping = false;
    std::string fenFilePath;
    std::string outputPath;
    std::string debugOutputPath;
    std::string weightsPath;
    int gamesPerFen = 1;
    int depth = 4;
    int movetimeMs = 0;
    int minSampleDepth = 4;
    int minSamplePieces = 5;
    int sampleWindowCp = 30;
    int samplePlies = 10;
    int maxPlies = 300;
    int skipDrawNearFifty = 15;
    double temperatureCp = 15.0;
    uint64_t seed = 0;
    bool helpRequested = false;
    bool seedProvided = false;
};

struct PendingSample {
    std::string rootFen;
    std::string evalFen;
    int depth = 0;
    int score = 0;
    int evalPieceCount = 0;
    Color evalSideToMove = WHITE;
};

constexpr int PROGRESS_REPORT_INTERVAL_GAMES = 100;

std::string trim(const std::string& text) {
    std::size_t start = 0;
    while (start < text.size() && std::isspace(static_cast<unsigned char>(text[start]))) start++;

    std::size_t end = text.size();
    while (end > start && std::isspace(static_cast<unsigned char>(text[end - 1]))) end--;
    return text.substr(start, end - start);
}

bool movesEqual(const Move& a, const Move& b) {
    return a.from() == b.from() && a.to() == b.to() && a.promotion() == b.promotion() &&
           a.isEnPassant() == b.isEnPassant() && a.isCastle() == b.isCastle() && a.isDoublePush() == b.isDoublePush();
}

void printUsage() {
    std::cout
        << "Usage: selfplay_collect --fen-file <path> --output <path> [options]\n"
        << "Match mode: selfplay_collect --match-config <json> --run-dir <dir> [--resume]\n"
        << "Options:\n"
        << "      --rule50-eval-damping     Damp search evals; retain raw NNUE labels\n"
        << "      --syzygy-path <dir>       Optional WDL table directory\n"
        << "      --syzygy-probe-limit <N>  Maximum pieces, 0..5 (default: "
        << SyzygyConfig{}.probeLimit << ")\n"
        << "      --syzygy-adjudicate       End games at eligible exact WDL outcomes\n"
        << "  -i, --fen-file <path>          Input FEN file\n"
        << "  -o, --output <path>            Output CSV path\n"
        << "  -g, --games-per-fen <N>        Number of self-play games per input FEN (default: 1)\n"
        << "  -d, --depth <N>                Fixed search depth when --movetime is not set (default: 4)\n"
        << "  -m, --movetime <ms>            Fixed movetime per move instead of fixed depth\n"
        << "      --min-sample-depth <N>     Only keep samples from searches at or above this depth (default: 4)\n"
        << "      --min-sample-pieces <N>    Skip eval leaves with fewer than N pieces, 0 disables (default: 5)\n"
        << "      --sample-window-cp <N>     Root-score window for stochastic move choice (default: 30)\n"
        << "      --temperature-cp <X>       Softmax temperature in centipawns (default: 15)\n"
        << "      --sample-plies <N>         Only sample root moves for the first N plies (default: 10)\n"
        << "  -x, --max-plies <N>            Declare a draw after this many plies (default: 300)\n"
        << "  -f, --skip-draw-near-fifty <N>\n"
        << "                                 In drawn games, skip samples with halfmove clock >= 100 - N (default: 15)\n"
        << "  -w, --weights <path>           Load external NNUE weights; failure is fatal\n"
        << "  -s, --seed <N>                 RNG seed for reproducible self-play (default: time/process-derived)\n"
        << "      --debug-output <path>      Optional richer CSV: root_fen,eval_fen,depth,score,result\n";
}

bool parseInt(const std::string& text, int& value) {
    try {
        value = std::stoi(text);
        return true;
    } catch (...) {
        return false;
    }
}

bool parseUInt64(const std::string& text, uint64_t& value) {
    try {
        value = std::stoull(text);
        return true;
    } catch (...) {
        return false;
    }
}

bool parseDouble(const std::string& text, double& value) {
    try {
        value = std::stod(text);
        return true;
    } catch (...) {
        return false;
    }
}

bool parseArgs(int argc, char** argv, Options& options) {
    for (int i = 1; i < argc; i++) {
        std::string arg = argv[i];
        auto requireValue = [&](const char* name) -> const char* {
            if (i + 1 >= argc) {
                std::cerr << "Missing value for " << name << "\n";
                return nullptr;
            }
            return argv[++i];
        };

        if (arg == "--rule50-eval-damping") { options.rule50EvalDamping = true;
        } else if (arg == "--syzygy-path") {
            const char* value = requireValue("--syzygy-path"); if (!value) return false;
            options.syzygy.path = value;
        } else if (arg == "--syzygy-probe-limit") {
            const char* value = requireValue("--syzygy-probe-limit");
            if (!value || !parseInt(value, options.syzygy.probeLimit) || options.syzygy.probeLimit < 0 || options.syzygy.probeLimit > 5) return false;
        } else if (arg == "--syzygy-adjudicate") { options.syzygyAdjudicate = true;
        } else if (arg == "--fen-file" || arg == "-i") {
            const char* value = requireValue("--fen-file");
            if (value == nullptr) return false;
            options.fenFilePath = value;
        } else if (arg == "--output" || arg == "-o") {
            const char* value = requireValue("--output");
            if (value == nullptr) return false;
            options.outputPath = value;
        } else if (arg == "--debug-output") {
            const char* value = requireValue("--debug-output");
            if (value == nullptr) return false;
            options.debugOutputPath = value;
        } else if (arg == "--weights" || arg == "-w") {
            const char* value = requireValue("--weights");
            if (value == nullptr) return false;
            options.weightsPath = value;
        } else if (arg == "--games-per-fen" || arg == "-g") {
            const char* value = requireValue("--games-per-fen");
            if (value == nullptr || !parseInt(value, options.gamesPerFen) || options.gamesPerFen <= 0) return false;
        } else if (arg == "--depth" || arg == "-d") {
            const char* value = requireValue("--depth");
            if (value == nullptr || !parseInt(value, options.depth) || options.depth <= 0) return false;
        } else if (arg == "--movetime" || arg == "-m") {
            const char* value = requireValue("--movetime");
            if (value == nullptr || !parseInt(value, options.movetimeMs) || options.movetimeMs <= 0) return false;
        } else if (arg == "--min-sample-depth") {
            const char* value = requireValue("--min-sample-depth");
            if (value == nullptr || !parseInt(value, options.minSampleDepth) || options.minSampleDepth < 0) return false;
        } else if (arg == "--min-sample-pieces") {
            const char* value = requireValue("--min-sample-pieces");
            if (value == nullptr || !parseInt(value, options.minSamplePieces) ||
                options.minSamplePieces < 0 || options.minSamplePieces > 32) {
                return false;
            }
        } else if (arg == "--sample-window-cp") {
            const char* value = requireValue("--sample-window-cp");
            if (value == nullptr || !parseInt(value, options.sampleWindowCp) || options.sampleWindowCp < 0) return false;
        } else if (arg == "--temperature-cp") {
            const char* value = requireValue("--temperature-cp");
            if (value == nullptr || !parseDouble(value, options.temperatureCp) || options.temperatureCp < 0.0) return false;
        } else if (arg == "--sample-plies") {
            const char* value = requireValue("--sample-plies");
            if (value == nullptr || !parseInt(value, options.samplePlies) || options.samplePlies < 0) return false;
        } else if (arg == "--max-plies" || arg == "-x") {
            const char* value = requireValue("--max-plies");
            if (value == nullptr || !parseInt(value, options.maxPlies) || options.maxPlies <= 0) return false;
        } else if (arg == "--skip-draw-near-fifty" || arg == "-f") {
            const char* value = requireValue("--skip-draw-near-fifty");
            if (value == nullptr || !parseInt(value, options.skipDrawNearFifty) ||
                options.skipDrawNearFifty < 0 || options.skipDrawNearFifty > 100) {
                return false;
            }
        } else if (arg == "--seed" || arg == "-s") {
            const char* value = requireValue("--seed");
            if (value == nullptr || !parseUInt64(value, options.seed)) return false;
            options.seedProvided = true;
        } else if (arg == "--help" || arg == "-h") {
            options.helpRequested = true;
            printUsage();
            return false;
        } else {
            std::cerr << "Unknown argument: " << arg << "\n";
            return false;
        }
    }

    if (options.fenFilePath.empty() || options.outputPath.empty()) return false;
    return true;
}

uint64_t splitmix64(uint64_t value) {
    value += 0x9e3779b97f4a7c15ULL;
    value = (value ^ (value >> 30)) * 0xbf58476d1ce4e5b9ULL;
    value = (value ^ (value >> 27)) * 0x94d049bb133111ebULL;
    return value ^ (value >> 31);
}

uint64_t currentProcessId() {
#ifdef _WIN32
    return static_cast<uint64_t>(_getpid());
#else
    return static_cast<uint64_t>(getpid());
#endif
}

uint64_t generateDefaultSeed() {
    auto wall = std::chrono::system_clock::now().time_since_epoch().count();
    auto steady = std::chrono::steady_clock::now().time_since_epoch().count();
    uint64_t seed = static_cast<uint64_t>(wall);
    seed ^= splitmix64(static_cast<uint64_t>(steady));
    seed ^= splitmix64(currentProcessId());
    return splitmix64(seed);
}

bool fileExists(const std::string& path) {
    std::ifstream input(path);
    return input.good();
}

std::vector<std::string> loadFens(const std::string& path) {
    std::ifstream input(path);
    std::vector<std::string> fens;
    std::string line;

    while (std::getline(input, line)) {
        line = trim(line);
        if (line.empty() || line[0] == '#') continue;
        fens.push_back(line);
    }
    return fens;
}

const RootMoveResult* findRootMoveResult(const SearchResult& result, const Move& move) {
    for (const RootMoveResult& rootMove : result.rootMoveResults) {
        if (movesEqual(rootMove.move, move)) return &rootMove;
    }
    return nullptr;
}

Move chooseMove(const SearchResult& result, int ply, const Options& options, std::mt19937_64& rng) {
    if (!result.hasMove) return Move{};
    if (ply >= options.samplePlies || result.rootMoveResults.empty()) return result.bestMove;

    int bestScore = result.rootMoveResults.front().score;
    for (const RootMoveResult& rootMove : result.rootMoveResults) {
        if (rootMove.score > bestScore) bestScore = rootMove.score;
    }

    std::vector<const RootMoveResult*> candidates;
    std::vector<double> weights;
    for (const RootMoveResult& rootMove : result.rootMoveResults) {
        if (bestScore - rootMove.score > options.sampleWindowCp) continue;
        candidates.push_back(&rootMove);
        if (options.temperatureCp <= 0.0) {
            weights.push_back(rootMove.score == bestScore ? 1.0 : 0.0);
        } else {
            weights.push_back(std::exp((rootMove.score - bestScore) / options.temperatureCp));
        }
    }

    if (candidates.empty()) return result.bestMove;
    if (options.temperatureCp <= 0.0) {
        for (const RootMoveResult* candidate : candidates) {
            if (candidate->score == bestScore) return candidate->move;
        }
        return result.bestMove;
    }

    std::discrete_distribution<std::size_t> distribution(weights.begin(), weights.end());
    return candidates[distribution(rng)]->move;
}

bool classifyTerminal(const Position& pos, bool moveLimitReached, int& whiteResult, std::string& reason) {
    Move legalMoves[MAX_MOVES];
    if (genLegalMoves(pos, legalMoves) == 0) {
        const bool mate = inCheck(pos, pos.state.sideToMove);
        whiteResult = mate ? (pos.state.sideToMove == WHITE ? -1 : 1) : 0;
        reason = mate ? "checkmate" : "stalemate"; return true;
    }
    if (isDrawByFiftyMove(pos) || isDrawByRepetition(pos) || moveLimitReached) {
        whiteResult = 0;
        reason = isDrawByFiftyMove(pos) ? "fifty_move" : isDrawByRepetition(pos) ? "repetition" : "maxplies";
        return true;
    }
    return false;
}

int sampleResultFromPerspective(int whiteResult, Color perspective) {
    return perspective == WHITE ? whiteResult : -whiteResult;
}

bool shouldKeepSample(const RootMoveResult& rootMove) {
    return rootMove.hasEval && !rootMove.evalInCheck && !rootMove.evalIsTerminal;
}

bool shouldKeepBestMoveSample(const SearchResult& result) {
    return result.bestMoveHasEval && !result.bestMoveEvalInCheck && !result.bestMoveEvalIsTerminal;
}

bool shouldSkipLowPieceSample(const PendingSample& sample, const Options& options) {
    return options.minSamplePieces > 0 && sample.evalPieceCount < options.minSamplePieces;
}

bool shouldSkipDrawNearFiftySample(const PendingSample& sample, int whiteResult, const Options& options) {
    if (whiteResult != 0 || options.skipDrawNearFifty <= 0) return false;
    Position evalPos = parseFEN(sample.evalFen);
    return evalPos.state.halfMove >= 100 - options.skipDrawNearFifty;
}

std::string formatDuration(std::chrono::seconds duration) {
    long long totalSeconds = duration.count();
    long long hours = totalSeconds / 3600;
    long long minutes = (totalSeconds % 3600) / 60;
    long long seconds = totalSeconds % 60;

    std::ostringstream out;
    out << std::setfill('0') << std::setw(2) << hours
        << ":" << std::setw(2) << minutes
        << ":" << std::setw(2) << seconds;
    return out.str();
}

std::string formatRate(double value) {
    std::ostringstream out;
    out << std::fixed << std::setprecision(2) << value;
    return out.str();
}

void printProgress(int completedGames, int totalGames, int totalSamples,
                   std::chrono::steady_clock::time_point startTime) {
    using namespace std::chrono;

    auto elapsed = duration_cast<seconds>(steady_clock::now() - startTime);
    double elapsedSeconds = std::max(1.0, static_cast<double>(elapsed.count()));
    double gamesPerSecond = completedGames / elapsedSeconds;
    double samplesPerSecond = totalSamples / elapsedSeconds;

    std::string eta = "unknown";
    if (gamesPerSecond > 0.0 && totalGames >= completedGames) {
        int remainingGames = totalGames - completedGames;
        auto etaSeconds = seconds(static_cast<long long>(std::llround(remainingGames / gamesPerSecond)));
        eta = formatDuration(etaSeconds);
    }

    std::cout << "Progress: " << completedGames << "/" << totalGames
              << " games, " << totalSamples << " samples, elapsed "
              << formatDuration(elapsed)
              << ", " << formatRate(gamesPerSecond) << " games/s"
              << ", " << formatRate(samplesPerSecond) << " samples/s"
              << ", ETA " << eta << "\n";
}

}  // namespace

int main(int argc, char** argv) {
    for (int i = 1; i < argc; ++i) {
        if (std::string(argv[i]) == "--match-config") return runSelfplayMatch(argc, argv);
    }
    Options options;
    if (!parseArgs(argc, argv, options)) {
        if (!options.helpRequested) printUsage();
        return options.helpRequested ? 0 : 1;
    }

    if (!options.weightsPath.empty()) {
        std::string error;
        if (!loadNnueWeightsFile(options.weightsPath, error)) {
            std::cerr << "fatal: failed to load NNUE weights from " << options.weightsPath << ": "
                      << error << "\n";
            return 1;
        }
        std::cerr << "info string loaded NNUE weights from " << options.weightsPath << "\n";
    }

    std::string tbError;
    if (!configureSyzygy(options.syzygy, tbError) || (options.syzygyAdjudicate && !syzygyAvailable())) {
        std::cerr << "fatal: " << (tbError.empty() ? "Syzygy adjudication requires enabled WDL tables" : tbError) << "\n"; return 1;
    }
    const std::string metadataPath = options.outputPath + ".metadata.json";
    if (fileExists(metadataPath)) { std::cerr << "Metadata already exists: " << metadataPath << "\n"; return 1; }
    nlohmann::json metadata = {{"schema", "chilo.selfplay_training_metadata.v1"},
        {"rule50_eval_damping", options.rule50EvalDamping},
        {"syzygy", {{"path",options.syzygy.path},{"probe_limit",options.syzygy.probeLimit},{"adjudicate",options.syzygyAdjudicate}}},
        {"wdl_files",nlohmann::json::array()},{"termination_counts",nlohmann::json::object()}};
    try { for (const auto& f : syzygyFiles()) metadata["wdl_files"].push_back({{"name",f.name},{"bytes",f.bytes},{"sha256",f.sha256}}); }
    catch (const std::exception& e) { std::cerr << e.what() << "\n"; return 1; }
    std::vector<std::string> fens = loadFens(options.fenFilePath);
    if (fens.empty()) {
        std::cerr << "No input FENs found in " << options.fenFilePath << "\n";
        return 1;
    }

    if (!options.debugOutputPath.empty() && options.outputPath == options.debugOutputPath) {
        std::cerr << "Output file and debug output file must be different paths\n";
        return 1;
    }
    if (fileExists(options.outputPath)) {
        std::cerr << "Output file already exists: " << options.outputPath << "\n";
        return 1;
    }
    if (!options.debugOutputPath.empty() && fileExists(options.debugOutputPath)) {
        std::cerr << "Debug output file already exists: " << options.debugOutputPath << "\n";
        return 1;
    }
    if (!options.seedProvided) {
        options.seed = generateDefaultSeed();
    }
    std::cout << "Using RNG seed " << options.seed << "\n";

    std::ofstream output(options.outputPath);
    if (!output) {
        std::cerr << "Failed to open output file " << options.outputPath << "\n";
        return 1;
    }
    output << "eval_fen,score,result\n";

    std::ofstream debugOutput;
    if (!options.debugOutputPath.empty()) {
        debugOutput.open(options.debugOutputPath);
        if (!debugOutput) {
            std::cerr << "Failed to open debug output file " << options.debugOutputPath << "\n";
            return 1;
        }
        debugOutput << "root_fen,eval_fen,depth,score,result\n";
    }

    std::mt19937_64 rng(options.seed);
    int totalGames = 0;
    int totalSamples = 0;
    const int scheduledGames = static_cast<int>(fens.size()) * options.gamesPerFen;
    auto startTime = std::chrono::steady_clock::now();

    for (const std::string& fen : fens) {
        for (int gameIndex = 0; gameIndex < options.gamesPerFen; gameIndex++) {
            Position pos = parseFEN(fen);
            resetDrawHistory(pos);

            std::vector<PendingSample> gameSamples;
            int whiteResult = 0;
            bool finished = false;
            std::string reason;

            for (int ply = 0; ply < options.maxPlies; ply++) {
                if (classifyTerminal(pos, false, whiteResult, reason)) {
                    finished = true;
                    break;
                }

                if (options.syzygyAdjudicate) {
                    auto wdl = probeSyzygyWdl(pos);
                    if (wdl != SyzygyWdl::Unavailable) {
                        whiteResult = syzygyOutcome(wdl) * (pos.state.sideToMove == WHITE ? 1 : -1);
                        reason = "tablebase_adjudication"; finished = true; break;
                    }
                }
                SearchLimits searchLimits{options.depth, options.movetimeMs, nullptr, nullptr};
                searchLimits.parameters.rule50EvalDamping = options.rule50EvalDamping;
                searchLimits.parameters.syzygySearchPolicy = SyzygySearchPolicy::Legacy;
                searchLimits.useSyzygy = syzygyAvailable();
                searchLimits.minSampleDepth = options.minSampleDepth;
                searchLimits.collectRootMoveResults = ply < options.samplePlies;
                searchLimits.collectBestMoveLeaf = true;
                SearchResult result = searchBestMove(pos, searchLimits);
                if (!result.hasMove) {
                    if (!classifyTerminal(pos, false, whiteResult, reason)) whiteResult = 0;
                    finished = true;
                    break;
                }

                Move chosenMove = chooseMove(result, ply, options, rng);
                const bool sampledRootChoice = ply < options.samplePlies;
                if (sampledRootChoice) {
                    const RootMoveResult* chosenRoot = findRootMoveResult(result, chosenMove);
                    if (chosenRoot != nullptr &&
                        shouldKeepSample(*chosenRoot) &&
                        result.depth >= options.minSampleDepth) {
                        gameSamples.push_back({positionToFEN(pos), chosenRoot->evalFen, result.depth,
                                               chosenRoot->evalScore, chosenRoot->evalPieceCount,
                                               chosenRoot->evalSideToMove});
                    }
                } else if (shouldKeepBestMoveSample(result) &&
                           result.depth >= options.minSampleDepth) {
                    gameSamples.push_back({positionToFEN(pos), result.bestMoveEvalFen, result.depth,
                                           result.bestMoveEvalScore, result.bestMoveEvalPieceCount,
                                           result.bestMoveEvalSideToMove});
                }

                Position before = pos;
                UndoState undoState;
                doMove(pos, chosenMove, undoState);
                recordRealMoveForDrawHistory(before, chosenMove, pos);
            }

            if (!finished) classifyTerminal(pos, true, whiteResult, reason);

            if (reason.empty()) reason = "search_failure";
            metadata["termination_counts"][reason] = metadata["termination_counts"].value(reason, 0) + 1;
            int writtenGameSamples = 0;
            for (const PendingSample& sample : gameSamples) {
                if (shouldSkipLowPieceSample(sample, options)) continue;
                if (shouldSkipDrawNearFiftySample(sample, whiteResult, options)) continue;

                int resultLabel = sampleResultFromPerspective(whiteResult, sample.evalSideToMove);
                output << sample.evalFen << "," << sample.score << "," << resultLabel << "\n";
                if (debugOutput) {
                    debugOutput << sample.rootFen << "," << sample.evalFen << "," << sample.depth
                                << "," << sample.score << "," << resultLabel << "\n";
                }
                writtenGameSamples++;
            }

            totalGames++;
            totalSamples += writtenGameSamples;
            if (totalGames % PROGRESS_REPORT_INTERVAL_GAMES == 0) {
                printProgress(totalGames, scheduledGames, totalSamples, startTime);
            }
        }
    }

    auto totalElapsed = std::chrono::duration_cast<std::chrono::seconds>(
        std::chrono::steady_clock::now() - startTime);
    metadata["seed"] = options.seed;
    metadata["games"] = totalGames; metadata["samples"] = totalSamples;
    std::ofstream metadataOut(metadataPath);
    metadataOut << metadata.dump(2) << "\n";
    metadataOut.close();
    if (!metadataOut) { std::cerr << "Failed to write " << metadataPath << "\n"; return 1; }
    std::cout << "Completed " << totalGames << " game(s), wrote " << totalSamples
              << " sample row(s), elapsed " << formatDuration(totalElapsed) << "\n";
    return 0;
}
