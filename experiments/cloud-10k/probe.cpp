// Flat margins only. Consume one full-history request per process.
#include "engine.h"
#include <iostream>
#include <sstream>
#include <stdexcept>

int main(int argc, char** argv) try {
    std::string error, line, start, fen, history;
    if (argc != 10 || !loadNnueWeightsFile(argv[1], error))
        throw std::runtime_error("required weights or arguments missing " + error);
    if (!std::getline(std::cin, line) || !std::getline(std::cin, start) ||
        !std::getline(std::cin, fen) || !std::getline(std::cin, history))
        throw std::runtime_error("truncated request");
    SearchLimits limits{};
    std::istringstream input(line);
    std::string rest;
    if (!(input >> limits.parameters.futilityMaxDepth >> limits.depth >> limits.nodeLimit) ||
        !std::getline(input, rest) || rest != " 0 0 - 0 0" || std::string(argv[7]) != "0" ||
        (limits.parameters.futilityMaxDepth != 3 && limits.parameters.futilityMaxDepth != 2) || limits.depth < 1 || !limits.nodeLimit)
        throw std::runtime_error("unsupported search request");
    for (int d = 1; d <= 5; ++d)
        limits.parameters.futilityMargins[d] = std::stoi(argv[d+1]);
    SearchContext context;
    context.clearForNewGame();
    Position pos = parseFEN(start);
    resetDrawHistory(context, pos);
    std::istringstream moves(history);
    for (std::string token; moves >> token;) {
        Move move;
        if (!parseUCIMove(pos, token, move)) throw std::runtime_error("illegal move");
        const Position before = pos;
        UndoState undo;
        doMove(pos, move, undo);
        recordRealMoveForDrawHistory(context, before, move, pos);
    }
    if (positionToFEN(pos) != fen) throw std::runtime_error("history mismatch");
    SearchTrace trace{};
    limits.trace = &trace;
    limits.usePartialRootResult = true;
    limits.infoCallback = [](const SearchResult& s, void*) {
        if (s.scoreIsLowerBound) return;
        std::cout << s.depth << " " << s.completedNodes << " " << moveToUCI(s.bestMove) << " " << s.score << "\n";
    };
    const auto r = searchBestMove(context, pos, limits);
    if (!r.hasMove) throw std::runtime_error("no move");
    std::cout << "partial " << r.scoreIsLowerBound << " " << trace.interruptedDepth << " " << trace.completedRootMoves << " " << (trace.interruptedDepth ? moveToUCI(trace.interruptedMove) : "-") << "\n";
    std::cout << "result " << moveToUCI(r.bestMove) << ' ' << r.score << ' ' << r.depth
              << ' ' << r.nodes << ' ' << r.completedNodes << " 0 " << r.stats.qnodes;
    for (int d = 1; d <= 5; ++d) std::cout << ' ' << r.stats.futilityPrunes[d];
    std::cout << '\n';
} catch (const std::exception& ex) {
    std::cerr << ex.what() << '\n';
    return 1;
}
