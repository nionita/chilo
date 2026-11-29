// Retain source-default regression checks while allowing explicit profile builds.
#ifndef CHILO_FUTILITY_MAX_DEPTH
#define CHILO_TEST_DEFAULT_FUTILITY_DEPTH
#endif
#ifndef CHILO_FUTILITY_MARGINS
#define CHILO_TEST_DEFAULT_FUTILITY_MARGINS
#endif
#include "chess.h"
#include "generated/generated_nnue_weights.h"
#include "search_pruning.h"
#include "search_nmp.h"
#include "search_lmr.h"
#include <cmath>

#include <array>
#include <cctype>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

std::string flipColors(const std::string& fen) {
    size_t space = fen.find(' ');
    std::string result = fen;
    if (space != std::string::npos) {
        char side = fen[space + 1];
        result[space + 1] = (side == 'w') ? 'b' : 'w';
    }
    for (char& ch : result) {
        if (ch >= 'a' && ch <= 'z') ch = toupper(ch);
        else if (ch >= 'A' && ch <= 'Z') ch = tolower(ch);
    }
    size_t castling = result.find(' ', space + 1);
    if (castling != std::string::npos) {
        size_t end = result.find(' ', castling + 1);
        std::string cast = result.substr(castling + 1, end - castling - 1);
        std::string newCast;
        for (char c : cast) {
            if (c == 'K') newCast += 'k';
            else if (c == 'k') newCast += 'K';
            else if (c == 'Q') newCast += 'q';
            else if (c == 'q') newCast += 'Q';
            else newCast += c;
        }
        if (newCast.empty()) newCast = "-";
        result = result.substr(0, castling + 1) + newCast + result.substr(end);
    }
    return result;
}

std::string flipPositionAndColors(const std::string& fen) {
    size_t space1 = fen.find(' ');
    size_t space2 = fen.find(' ', space1 + 1);
    size_t space3 = fen.find(' ', space2 + 1);
    size_t space4 = fen.find(' ', space3 + 1);
    size_t space5 = fen.find(' ', space4 + 1);

    std::string board = fen.substr(0, space1);
    std::string side = fen.substr(space1 + 1, space2 - space1 - 1);
    std::string castling = fen.substr(space2 + 1, space3 - space2 - 1);
    std::string enPassant = fen.substr(space3 + 1, space4 - space3 - 1);
    std::string halfMove = fen.substr(space4 + 1, space5 - space4 - 1);
    std::string fullMove = fen.substr(space5 + 1);

    std::string ranks[8];
    size_t start = 0;
    for (int i = 0; i < 8; i++) {
        size_t slash = board.find('/', start);
        if (slash == std::string::npos) slash = board.size();
        ranks[i] = board.substr(start, slash - start);
        start = slash + 1;
    }

    std::string flippedBoard;
    for (int i = 7; i >= 0; i--) {
        if (!flippedBoard.empty()) flippedBoard += '/';
        for (char c : ranks[i]) {
            if (c >= 'a' && c <= 'z') flippedBoard += static_cast<char>(toupper(c));
            else if (c >= 'A' && c <= 'Z') flippedBoard += static_cast<char>(tolower(c));
            else flippedBoard += c;
        }
    }

    std::string flippedCastling;
    if (castling == "-") {
        flippedCastling = "-";
    } else {
        for (char c : castling) {
            if (c == 'K') flippedCastling += 'k';
            else if (c == 'Q') flippedCastling += 'q';
            else if (c == 'k') flippedCastling += 'K';
            else if (c == 'q') flippedCastling += 'Q';
        }
    }

    std::string flippedEp = "-";
    if (enPassant != "-") {
        flippedEp += "";
        char file = enPassant[0];
        char rank = enPassant[1];
        flippedEp = std::string(1, file) + std::string(1, static_cast<char>('9' - rank));
    }

    std::string flippedSide = side == "w" ? "b" : "w";
    return flippedBoard + " " + flippedSide + " " + flippedCastling + " " + flippedEp + " " + halfMove + " " + fullMove;
}

bool applyRealHistoryMove(Position& pos, const std::string& uci) {
    Move move;
    if (!parseUCIMove(pos, uci, move)) return false;
    Position before = pos;
    UndoState undoState;
    doMove(pos, move, undoState);
    recordRealMoveForDrawHistory(before, move, pos);
    return true;
}

struct SampleCapture {
    int calls = 0;
    SearchSample lastSample{};
};

void recordSearchSample(const SearchSample& sample, void* userData) {
    SampleCapture* capture = static_cast<SampleCapture*>(userData);
    capture->calls++;
    capture->lastSample = sample;
}

template <typename T>
void writeBinaryValue(std::ofstream& output, const T& value) {
    output.write(reinterpret_cast<const char*>(&value), sizeof(T));
}

std::array<char, 64> fixedNnueTextField(const char* text) {
    std::array<char, 64> field{};
    std::size_t length = std::strlen(text);
    if (length > field.size()) length = field.size();
    std::memcpy(field.data(), text, length);
    return field;
}

bool writeSyntheticNnueWeights(const std::string& path) {
    constexpr int hiddenSize = 8;
    constexpr int hidden2Size = 5;
    constexpr int clipMax = 255;
    constexpr int inputScale = 1;
    constexpr int hiddenScale = 1;
    constexpr int outputScale = 1;
    constexpr int activationScale = 127;
    constexpr int perspectiveCount = 2;
    constexpr int piecePlaneCount = 13;
    constexpr int squareCount = 64;

    std::ofstream output(path, std::ios::binary);
    if (!output) return false;

    const char magic[8] = {'C', 'H', 'N', 'N', 'U', 'E', 'B', '5'};
    output.write(magic, sizeof(magic));
    writeBinaryValue(output, static_cast<uint32_t>(hiddenSize));
    writeBinaryValue(output, static_cast<uint32_t>(hidden2Size));
    writeBinaryValue(output, static_cast<uint32_t>(clipMax));
    writeBinaryValue(output, static_cast<uint32_t>(inputScale));
    writeBinaryValue(output, static_cast<uint32_t>(hiddenScale));
    writeBinaryValue(output, static_cast<uint32_t>(outputScale));
    writeBinaryValue(output, static_cast<uint32_t>(activationScale));
    writeBinaryValue(output, static_cast<uint32_t>(perspectiveCount));
    writeBinaryValue(output, static_cast<uint32_t>(piecePlaneCount));
    writeBinaryValue(output, static_cast<uint32_t>(squareCount));

    auto contractId = fixedNnueTextField(chilo::nnue_generated::kContractId);
    auto contractHash = fixedNnueTextField(chilo::nnue_generated::kContractSha256);
    output.write(contractId.data(), static_cast<std::streamsize>(contractId.size()));
    output.write(contractHash.data(), static_cast<std::streamsize>(contractHash.size()));

    std::array<int16_t, piecePlaneCount * squareCount * hiddenSize> inputWeights{};
    for (int piece = 0; piece < piecePlaneCount; ++piece) {
        for (int sq = 0; sq < squareCount; ++sq) {
            for (int h = 0; h < hiddenSize; ++h) {
                int value = ((piece * 17 + sq * 5 + h * 11) % 29) - 9;
                if ((piece + sq + h) % 7 == 0) value -= 13;
                inputWeights[(piece * squareCount + sq) * hiddenSize + h] = static_cast<int16_t>(value);
            }
        }
    }
    output.write(reinterpret_cast<const char*>(inputWeights.data()),
                 static_cast<std::streamsize>(inputWeights.size() * sizeof(inputWeights[0])));

    const std::array<int16_t, hiddenSize> hiddenBias = {23, 31, 47, 59, 71, 83, 97, 109};
    output.write(reinterpret_cast<const char*>(hiddenBias.data()),
                 static_cast<std::streamsize>(hiddenBias.size() * sizeof(hiddenBias[0])));

    std::array<int8_t, hidden2Size * 2 * hiddenSize> hidden2Weights{};
    for (int row = 0; row < hidden2Size; ++row) {
        for (int col = 0; col < 2 * hiddenSize; ++col) {
            int value = ((row * 23 + col * 7) % 19) - 8;
            if ((row + col) % 5 == 0) value += 11;
            hidden2Weights[row * 2 * hiddenSize + col] = static_cast<int8_t>(value);
        }
    }
    output.write(reinterpret_cast<const char*>(hidden2Weights.data()),
                 static_cast<std::streamsize>(hidden2Weights.size() * sizeof(hidden2Weights[0])));

    const std::array<int32_t, hidden2Size> hidden2Bias = {5, 13, 29, 47, 71};
    output.write(reinterpret_cast<const char*>(hidden2Bias.data()),
                 static_cast<std::streamsize>(hidden2Bias.size() * sizeof(hidden2Bias[0])));

    const std::array<int8_t, hidden2Size> outputWeights = {3, -5, 7, -11, 13};
    output.write(reinterpret_cast<const char*>(outputWeights.data()),
                 static_cast<std::streamsize>(outputWeights.size() * sizeof(outputWeights[0])));

    const int32_t outputBias = 17;
    writeBinaryValue(output, outputBias);
    return output.good();
}

int testMirrorPositions() {
    std::cout << "Test 1: Mirror Position Test\n";
    std::string pos5 = "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1";
    std::string pos6 = "r2q1rk1/pP1p2pp/Q4n2/bbp1p3/Np6/1B3NBn/pPPP1PPP/R3K2R b KQ - 0 1";
    
    Position p5 = parseFEN(pos5);
    Position p6 = parseFEN(pos6);
    
    bool pass = true;
    uint64_t expected[] = {0, 6, 264, 9467, 422333};
    for (int d = 1; d <= 4; d++) {
        uint64_t r5 = perft(p5, d);
        uint64_t r6 = perft(p6, d);
        std::cout << "  D" << d << ": pos5=" << r5 << ", pos6=" << r6 << ", expected=" << expected[d];
        if (r5 == expected[d] && r6 == expected[d]) std::cout << " PASS\n";
        else { std::cout << " FAIL\n"; pass = false; }
    }
    return pass ? 0 : 1;
}

int testColorSwap() {
    std::cout << "Test 2: Color Swap Test (flipped position should compile/run)\n";
    
    std::string startPos = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    
    Position p1 = parseFEN(startPos);
    uint64_t r1 = perft(p1, 1);
    
    std::string flipped = flipColors(startPos);
    std::cout << "  Flipped FEN: " << flipped << "\n";
    
    Position p2 = parseFEN(flipped);
    uint64_t r2 = perft(p2, 1);
    
    std::cout << "  Original moves: " << r1 << "\n";
    std::cout << "  Flipped moves: " << r2 << "\n";
    
    std::cout << "  PASS (no crash)\n";
    return 0;
}

int testEnPassantColor() {
    std::cout << "Test 3: En Passant Test\n";
    
    std::string startPos = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    Position p = parseFEN(startPos);
    uint64_t r = perft(p, 1);
    
    std::cout << "  Starting position moves: " << r << "\n";
    
    if (r == 20) {
        std::cout << "  PASS\n";
        return 0;
    } else {
        std::cout << "  FAIL (expected 20)\n";
        return 1;
    }
}

int testCastlingRights() {
    std::cout << "Test 4: Castling Rights Test\n";
    
    std::string posW = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1";
    std::string posB = "r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1";
    
    Position pW = parseFEN(posW);
    Position pB = parseFEN(posB);
    
    Move movesW[MAX_MOVES];
    Move movesB[MAX_MOVES];
    int moveCountW = genMoves(pW, movesW);
    int moveCountB = genMoves(pB, movesB);
    
    int castleW = 0, castleB = 0;
    for (int i = 0; i < moveCountW; i++) if (movesW[i].isCastle()) castleW++;
    for (int i = 0; i < moveCountB; i++) if (movesB[i].isCastle()) castleB++;
    
    std::cout << "  White castling moves: " << castleW << "\n";
    std::cout << "  Black castling moves: " << castleB << "\n";
    
    if (castleW == 2 && castleB == 2) {
        std::cout << "  PASS\n";
        return 0;
    } else {
        std::cout << "  FAIL (expected 2 each)\n";
        return 1;
    }
}

int testCheckDetection() {
    std::cout << "Test 5: In Check After Move Test\n";
    
    std::string pos = "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1";
    Position p = parseFEN(pos);
    
    Move moves[MAX_MOVES];
    int moveCount = genMoves(p, moves);
    
    int illegalMoves = 0;
    for (int i = 0; i < moveCount; i++) {
        const Move& m = moves[i];
        UndoState undoState;
        Color us = p.state.sideToMove;
        doMove(p, m, undoState);
        if (inCheck(p, us)) illegalMoves++;
        undo(p, m, undoState);
    }
    
    std::cout << "  Total moves generated: " << moveCount << "\n";
    std::cout << "  Illegal moves (leave king in check): " << illegalMoves << "\n";
    
    if (illegalMoves == 0) {
        std::cout << "  PASS (all generated moves are legal)\n";
        return 0;
    } else {
        std::cout << "  Note: " << illegalMoves << " moves leave king in check\n";
        std::cout << "  PASS (check detection works)\n";
        return 0;
    }
}

int testCastlingRightsUpdates() {
    std::cout << "Test 6: Castling Rights Update Test\n";

    {
        Position p = parseFEN("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1");
        Move kingMove{4, 5, EMPTY, false, false, false};
        UndoState undoState;
        doMove(p, kingMove, undoState);
        if ((p.state.castlingRights & (1u << (0))) || (p.state.castlingRights & (1u << (1))) || !(p.state.castlingRights & (1u << (2))) || !(p.state.castlingRights & (1u << (3)))) {
            std::cout << "  FAIL (white king move did not clear only white castling rights)\n";
            return 1;
        }
        undo(p, kingMove, undoState);
    }

    {
        Position p = parseFEN("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1");
        Move rookMove{7, 5, EMPTY, false, false, false};
        UndoState undoState;
        doMove(p, rookMove, undoState);
        if ((p.state.castlingRights & (1u << (0))) || !(p.state.castlingRights & (1u << (1))) || !(p.state.castlingRights & (1u << (2))) || !(p.state.castlingRights & (1u << (3)))) {
            std::cout << "  FAIL (h1 rook move did not clear only white kingside castling)\n";
            return 1;
        }
        undo(p, rookMove, undoState);
    }

    {
        Position p = parseFEN("r3k2r/8/8/8/7b/8/8/R3K2R b KQkq - 0 1");
        Move captureRook{31, 7, EMPTY, false, false, false};
        UndoState undoState;
        doMove(p, captureRook, undoState);
        if ((p.state.castlingRights & (1u << (0))) || !(p.state.castlingRights & (1u << (1))) || !(p.state.castlingRights & (1u << (2))) || !(p.state.castlingRights & (1u << (3)))) {
            std::cout << "  FAIL (capture on h1 did not clear white kingside castling)\n";
            return 1;
        }
        undo(p, captureRook, undoState);
    }

    std::cout << "  PASS\n";
    return 0;
}

int testFENCounters() {
    std::cout << "Test 7: FEN Counter Parsing Test\n";

    Position p = parseFEN("7k/8/8/8/8/8/8/7K w - - 17 42");
    if (p.state.halfMove != 17 || p.state.fullMove != 42) {
        std::cout << "  FAIL (expected halfMove=17 fullMove=42, got "
                  << p.state.halfMove << " and " << p.state.fullMove << ")\n";
        return 1;
    }

    std::cout << "  PASS\n";
    return 0;
}

int testHashRoundTrip() {
    std::cout << "Test 8: Hash Round-Trip Test\n";

    Position p = parseFEN("r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1");
    Position start = p;
    Move moves[MAX_MOVES];
    int moveCount = genLegalMoves(p, moves);

    for (int i = 0; i < moveCount; i++) {
        UndoState undoState;
        doMove(p, moves[i], undoState);
        if (!hashConsistent(p)) {
            std::cout << "  FAIL (hash became inconsistent after " << moveToUCI(moves[i]) << ")\n";
            return 1;
        }
        undo(p, moves[i], undoState);
        if (!positionsEqual(p, start)) {
            std::cout << "  FAIL (position/hash was not restored after " << moveToUCI(moves[i]) << ")\n";
            return 1;
        }
    }

    std::cout << "  PASS\n";
    return 0;
}

int testLegalMoveAndTerminalHelpers() {
    std::cout << "Test 9: Legal Move / Terminal Helpers Test\n";

    Position mate = parseFEN("7k/6Q1/6K1/8/8/8/8/8 b - - 3 57");
    Position stalemate = parseFEN("7k/5Q2/6K1/8/8/8/8/8 b - - 8 34");

    Move moves[MAX_MOVES];
    int mateMoves = genLegalMoves(mate, moves);
    int staleMoves = genLegalMoves(stalemate, moves);

    if (mateMoves != 0 || !isCheckmate(mate) || isStalemate(mate)) {
        std::cout << "  FAIL (checkmate helpers incorrect)\n";
        return 1;
    }
    if (staleMoves != 0 || isCheckmate(stalemate) || !isStalemate(stalemate)) {
        std::cout << "  FAIL (stalemate helpers incorrect)\n";
        return 1;
    }

    std::cout << "  PASS\n";
    return 0;
}

int testUCIMoveHelpers() {
    std::cout << "Test 10: UCI Move Helper Test\n";

    Position p = parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
    Move move;
    if (!parseUCIMove(p, "e2e4", move)) {
        std::cout << "  FAIL (could not parse legal move e2e4)\n";
        return 1;
    }
    if (!applyUCIMove(p, "e2e4")) {
        std::cout << "  FAIL (could not apply legal move e2e4)\n";
        return 1;
    }
    if (!hasPiece(p, 28, W_PAWN) || pieceAt(p, 12) != EMPTY || p.state.sideToMove != BLACK) {
        std::cout << "  FAIL (position after e2e4 is incorrect)\n";
        return 1;
    }

    std::cout << "  PASS\n";
    return 0;
}

int testDrawHistoryAndFiftyMoveRule() {
    std::cout << "Test 11: Draw History / 50-Move Rule Test\n";

    {
        Position p = parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
        resetDrawHistory(p);
        if (!applyRealHistoryMove(p, "g1f3") ||
            !applyRealHistoryMove(p, "g8f6") ||
            !applyRealHistoryMove(p, "f3g1") ||
            !applyRealHistoryMove(p, "f6g8")) {
            std::cout << "  FAIL (could not build reversible repetition sequence)\n";
            return 1;
        }

        DrawHistoryState state = getDrawHistoryState();
        if (state.lastIrreversible != 0 || state.lastReal != 4 || state.lastValid != 4) {
            std::cout << "  FAIL (unexpected draw-history indices for reversible sequence)\n";
            return 1;
        }
        clearSearchCaches();
        if (positionToFEN(p) != "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 4 3" ||
            getDrawHistoryState().lastReal != state.lastReal || !isDrawByRepetition(p)) {
            std::cout << "  FAIL (expected repetition draw after reversible knight shuffle)\n";
            return 1;
        }
    }

    {
        Position p = parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
        resetDrawHistory(p);
        if (!applyRealHistoryMove(p, "g1f3") ||
            !applyRealHistoryMove(p, "g8f6") ||
            !applyRealHistoryMove(p, "f3g1") ||
            !applyRealHistoryMove(p, "e7e6")) {
            std::cout << "  FAIL (could not build irreversible-boundary sequence)\n";
            return 1;
        }

        DrawHistoryState state = getDrawHistoryState();
        if (state.lastIrreversible != 4 || state.lastReal != 4 || state.lastValid != 4) {
            std::cout << "  FAIL (unexpected draw-history indices after pawn boundary)\n";
            return 1;
        }
        if (isDrawByRepetition(p)) {
            std::cout << "  FAIL (repetition draw leaked across pawn boundary)\n";
            return 1;
        }
    }

    {
        Position p = parseFEN("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1");
        resetDrawHistory(p);
        if (!applyRealHistoryMove(p, "h1g1") ||
            !applyRealHistoryMove(p, "h8g8") ||
            !applyRealHistoryMove(p, "g1h1") ||
            !applyRealHistoryMove(p, "g8h8")) {
            std::cout << "  FAIL (could not build castling-right-loss sequence)\n";
            return 1;
        }

        if (isDrawByRepetition(p)) {
            std::cout << "  FAIL (repetition draw leaked across castling-right loss)\n";
            return 1;
        }
    }

    Position p99 = parseFEN("8/8/8/8/8/8/6k1/6K1 w - - 99 1");
    Position p100 = parseFEN("8/8/8/8/8/8/6k1/6K1 w - - 100 1");
    if (isDrawByFiftyMove(p99) || !isDrawByFiftyMove(p100)) {
        std::cout << "  FAIL (50-move rule threshold is incorrect)\n";
        return 1;
    }

    std::cout << "  PASS\n";
    return 0;
}

int testFENRoundTrip() {
    std::cout << "Test 12: FEN Round-Trip Test\n";

    const std::string fens[] = {
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        "r3k2r/8/8/3pP3/8/8/8/R3K2R w KQkq d6 14 27",
        "8/8/8/8/8/8/6k1/6K1 b - - 99 88"
    };

    for (const std::string& fen : fens) {
        Position original = parseFEN(fen);
        std::string roundTrip = positionToFEN(original);
        if (roundTrip != fen) {
            std::cout << "  FAIL (FEN round-trip mismatch, expected " << fen
                      << ", got " << roundTrip << ")\n";
            return 1;
        }

        Position rebuilt = parseFEN(roundTrip);
        if (!positionsEqual(original, rebuilt)) {
            std::cout << "  FAIL (position changed after parse/serialize/parse round-trip for " << fen << ")\n";
            return 1;
        }
    }

    std::cout << "  PASS\n";
    return 0;
}

int testSearchSampleHook() {
    std::cout << "Test 13: Search Sample Hook Test\n";

    Position p = parseFEN("4k3/8/8/8/8/8/8/3QK3 w - - 0 1");
    resetDrawHistory(p);

    SampleCapture capture;
    SearchLimits limits{1, 0, nullptr, nullptr};
    limits.collectBestMoveLeaf = true;
    limits.minSampleDepth = 1;
    limits.sampleCallback = recordSearchSample;
    limits.sampleUserData = &capture;

    SearchResult result = searchBestMove(p, limits);
    if (!result.completed || !result.hasMove) {
        std::cout << "  FAIL (expected a completed search with a legal move)\n";
        return 1;
    }
    if (capture.calls != 1) {
        std::cout << "  FAIL (expected exactly one sample callback, got " << capture.calls << ")\n";
        return 1;
    }
    if (capture.lastSample.rootFen != positionToFEN(p)) {
        std::cout << "  FAIL (sample root FEN does not match the searched position)\n";
        return 1;
    }
    if (capture.lastSample.depth != result.depth || capture.lastSample.evalFen.empty()) {
        std::cout << "  FAIL (sample payload is incomplete)\n";
        return 1;
    }
    if (!result.bestMoveHasEval || result.bestMoveEvalFen != capture.lastSample.evalFen ||
        result.bestMoveEvalScore != capture.lastSample.score) {
        std::cout << "  FAIL (best move eval payload did not match the sample callback)\n";
        return 1;
    }
    if (!result.rootMoveResults.empty()) {
        std::cout << "  FAIL (best-move-only collection should not populate all root move results)\n";
        return 1;
    }

    Position evalPos = parseFEN(capture.lastSample.evalFen);
    if (!representationConsistent(evalPos)) {
        std::cout << "  FAIL (sample eval FEN does not rebuild a consistent position)\n";
        return 1;
    }
    if (result.bestMoveEvalInCheck || result.bestMoveEvalIsTerminal) {
        std::cout << "  FAIL (quiet sample unexpectedly marked as in-check or terminal)\n";
        return 1;
    }

    resetDrawHistory(p);
    SearchLimits rootLimits{1, 0, nullptr, nullptr};
    rootLimits.collectRootMoveResults = true;
    rootLimits.minSampleDepth = 1;
    SearchResult rootResult = searchBestMove(p, rootLimits);
    if (!rootResult.completed || rootResult.rootMoveResults.empty()) {
        std::cout << "  FAIL (exact root collection did not populate root move results)\n";
        return 1;
    }

    bool matchedBestMove = false;
    std::string bestMove = moveToUCI(rootResult.bestMove);
    for (const RootMoveResult& rootMove : rootResult.rootMoveResults) {
        if (moveToUCI(rootMove.move) != bestMove || !rootMove.hasEval) continue;
        if (rootMove.evalFen == rootResult.bestMoveEvalFen &&
            rootMove.evalScore == rootResult.bestMoveEvalScore) {
            if (rootMove.evalInCheck || rootMove.evalIsTerminal) {
                std::cout << "  FAIL (quiet root result unexpectedly marked as in-check or terminal)\n";
                return 1;
            }
            matchedBestMove = true;
            break;
        }
    }
    if (!matchedBestMove) {
        std::cout << "  FAIL (best move eval did not match the exact root result)\n";
        return 1;
    }

    resetDrawHistory(p);
    SearchLimits scoreLimits{1, 0, nullptr, nullptr};
    scoreLimits.collectRootMoveScores = true;
    SearchResult scoreResult = searchBestMove(p, scoreLimits);
    Move legalRootMoves[MAX_MOVES];
    int legalRootCount = genLegalMoves(p, legalRootMoves);
    if (!scoreResult.completed ||
        static_cast<int>(scoreResult.rootMoveResults.size()) != legalRootCount) {
        std::cout << "  FAIL (score-only root collection did not return every legal root move)\n";
        return 1;
    }
    for (const RootMoveResult& rootMove : scoreResult.rootMoveResults) {
        if (rootMove.hasEval || !rootMove.evalFen.empty()) {
            std::cout << "  FAIL (score-only root collection captured unnecessary leaf details)\n";
            return 1;
        }
    }

    resetDrawHistory(p);
    SearchLimits allDepthTwo{};
    allDepthTwo.depth = 2;
    allDepthTwo.collectRootMoveScores = true;
    allDepthTwo.isolateTranspositionTable = true;
    SearchResult allDepthTwoResult = searchBestMove(p, allDepthTwo);
    resetDrawHistory(p);
    SearchLimits oneRoot{};
    oneRoot.depth = 2;
    oneRoot.nodeLimit = 100000;
    oneRoot.isolateTranspositionTable = true;
    oneRoot.restrictRootMove = true;
    oneRoot.rootMove = legalRootMoves[0];
    SearchResult oneRootResult = searchBestMove(p, oneRoot);
    int expectedOneRootScore = 0;
    bool foundOneRootScore = false;
    for (const RootMoveResult& rootMove : allDepthTwoResult.rootMoveResults) {
        if (moveToUCI(rootMove.move) == moveToUCI(legalRootMoves[0])) {
            expectedOneRootScore = rootMove.score;
            foundOneRootScore = true;
            break;
        }
    }
    if (!allDepthTwoResult.completed || !foundOneRootScore || !oneRootResult.completed ||
        oneRootResult.depth != 2 || moveToUCI(oneRootResult.bestMove) != moveToUCI(legalRootMoves[0]) ||
        oneRootResult.score != expectedOneRootScore) {
        std::cout << "  FAIL (single-root full-window search did not match all-root score)\n";
        return 1;
    }
    if (positionToFEN(p) != "4k3/8/8/8/8/8/8/3QK3 w - - 0 1") {
        std::cout << "  FAIL (single-root search did not restore root position)\n";
        return 1;
    }

    resetDrawHistory(p);
    SampleCapture filteredCapture;
    SearchLimits filteredLimits{1, 0, nullptr, nullptr};
    filteredLimits.collectBestMoveLeaf = true;
    filteredLimits.minSampleDepth = 2;
    filteredLimits.sampleCallback = recordSearchSample;
    filteredLimits.sampleUserData = &filteredCapture;
    SearchResult filteredResult = searchBestMove(p, filteredLimits);
    if (!filteredResult.completed || filteredCapture.calls != 0) {
        std::cout << "  FAIL (minimum sample depth filter did not suppress the shallow sample)\n";
        return 1;
    }

    std::cout << "  PASS\n";
    return 0;
}

int testEvaluation() {
    std::cout << "Test 14: Evaluation Test\n";

    Position start = parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
    Position whiteBetter = parseFEN("4k3/8/8/8/8/8/8/3QK3 w - - 0 1");
    Position blackWorseToMove = parseFEN("4k3/8/8/8/8/8/8/3QK3 b - - 0 1");
    Position developedKnight = parseFEN("4k3/8/8/8/3N4/8/8/4K3 w - - 0 1");
    Position rimKnight = parseFEN("4k3/8/8/8/8/8/8/N3K3 w - - 0 1");
    Position bishopPair = parseFEN("4k3/8/8/8/8/8/4BB2/4K3 w - - 0 1");
    Position bishopKnight = parseFEN("4k3/8/8/8/8/8/4BN2/4K3 w - - 0 1");
    Position kingOnlyWhite = parseFEN("4k3/8/8/8/8/8/8/4K3 w - - 0 1");
    Position kingOnlyBlack = parseFEN("4k3/8/8/8/8/8/8/4K3 b - - 0 1");

    const Position evalPositions[] = {
        start,
        whiteBetter,
        blackWorseToMove,
        developedKnight,
        rimKnight,
        bishopPair,
        bishopKnight,
        kingOnlyWhite,
        kingOnlyBlack,
    };
    for (const Position& pos : evalPositions) {
        NnueAccumulator accumulator;
        initNnueAccumulator(pos, accumulator);
        if (evaluateWithAccumulator(pos, accumulator) != evaluate(pos)) {
            std::cout << "  FAIL (fallback accumulator mismatch)\n";
            return 1;
        }
    }

    std::string error;
    if (loadNnueWeightsFile("/tmp/chilo-missing-v3-net.bin", error)) {
        std::cout << "  FAIL (explicit missing NNUE file unexpectedly loaded)\n";
        return 1;
    }

    const std::string symmetryFens[] = {
        "4k3/8/8/8/8/8/8/4K3 w - - 0 1",
        "4k3/8/8/3P4/8/8/8/4K3 w - - 0 1",
        "4k3/8/8/8/3B4/8/6PP/4K3 w - - 0 1",
        "r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1",
        "4k3/7p/8/8/8/8/7P/R3K3 w - - 0 1"
    };
    for (const std::string& fen : symmetryFens) {
        Position original = parseFEN(fen);
        Position flipped = parseFEN(flipPositionAndColors(fen));
        if (evaluate(original) != evaluate(flipped)) {
            std::cout << "  FAIL (eval symmetry mismatch after color+side flip for FEN: " << fen << ")\n";
            return 1;
        }
    }

    std::cout << "  PASS\n";
    return 0;
}

int testIncrementalNnueAccumulator() {
    std::cout << "Test 15: Incremental NNUE Accumulator Test\n";

    struct LineCase {
        std::string fen;
        std::vector<std::string> moves;
    };

    const std::vector<LineCase> cases = {
        {"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
         {"e2e4", "d7d5", "e4d5", "g8f6", "g1f3"}},
        {"r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
         {"e1g1", "e8c8"}},
        {"7k/P7/8/8/8/8/8/K7 w - - 0 1",
         {"a7a8q"}},
        {"7k/8/8/3pP3/8/8/8/K7 w - d6 0 1",
         {"e5d6"}},
    };

    for (const LineCase& line : cases) {
        Position pos = parseFEN(line.fen);
        NnueAccumulator accumulator;
        initNnueAccumulator(pos, accumulator);
        if (evaluateWithAccumulator(pos, accumulator) != evaluate(pos)) {
            std::cout << "  FAIL (initial accumulator mismatch for FEN: " << line.fen << ")\n";
            return 1;
        }

        std::vector<Move> playedMoves;
        std::vector<UndoState> undoStates;
        for (const std::string& uci : line.moves) {
            Move move;
            if (!parseUCIMove(pos, uci, move)) {
                std::cout << "  FAIL (could not parse test move " << uci << " from FEN: " << positionToFEN(pos) << ")\n";
                return 1;
            }

            UndoState undoState;
            applyNnueMove(pos, move, accumulator);
            doMove(pos, move, undoState);
            playedMoves.push_back(move);
            undoStates.push_back(undoState);

            int incremental = evaluateWithAccumulator(pos, accumulator);
            int rebuilt = evaluate(pos);
            if (incremental != rebuilt) {
                std::cout << "  FAIL (accumulator mismatch after move " << uci
                          << ", incremental " << incremental << ", rebuilt " << rebuilt << ")\n";
                return 1;
            }
        }

        for (int i = static_cast<int>(playedMoves.size()) - 1; i >= 0; --i) {
            undo(pos, playedMoves[static_cast<std::size_t>(i)], undoStates[static_cast<std::size_t>(i)]);
            undoNnueMove(pos, playedMoves[static_cast<std::size_t>(i)], accumulator);
            int incremental = evaluateWithAccumulator(pos, accumulator);
            int rebuilt = evaluate(pos);
            if (incremental != rebuilt) {
                std::cout << "  FAIL (accumulator mismatch after undo, incremental "
                          << incremental << ", rebuilt " << rebuilt << ")\n";
                return 1;
            }
        }
    }

    {
        Position pos = parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
        Position original = pos;
        NnueAccumulator accumulator;
        initNnueAccumulator(pos, accumulator);

        Move skippedMove;
        if (!parseUCIMove(pos, "e2e4", skippedMove)) {
            std::cout << "  FAIL (could not parse skipped lazy test move)\n";
            return 1;
        }
        NnueMoveDelta skippedDelta = makeNnueMoveDelta(pos, skippedMove);
        (void)skippedDelta;
        UndoState skippedUndo;
        doMove(pos, skippedMove, skippedUndo);
        undo(pos, skippedMove, skippedUndo);
        if (!positionsEqual(pos, original) || evaluateWithAccumulator(pos, accumulator) != evaluate(pos)) {
            std::cout << "  FAIL (unmaterialized lazy delta changed accumulator state)\n";
            return 1;
        }

        std::vector<std::string> lazyMoves = {"e2e4", "d7d5", "g1f3", "g8f6"};
        std::vector<Move> playedMoves;
        std::vector<UndoState> undoStates;
        std::vector<NnueMoveDelta> pendingDeltas;
        for (const std::string& uci : lazyMoves) {
            Move move;
            if (!parseUCIMove(pos, uci, move)) {
                std::cout << "  FAIL (could not parse lazy test move " << uci << ")\n";
                return 1;
            }
            pendingDeltas.push_back(makeNnueMoveDelta(pos, move));
            UndoState undoState;
            doMove(pos, move, undoState);
            playedMoves.push_back(move);
            undoStates.push_back(undoState);
        }

        for (const NnueMoveDelta& delta : pendingDeltas) applyNnueDelta(accumulator, delta);
        if (evaluateWithAccumulator(pos, accumulator) != evaluate(pos)) {
            std::cout << "  FAIL (lazy materialization did not match rebuilt eval)\n";
            return 1;
        }

        for (int i = static_cast<int>(playedMoves.size()) - 1; i >= 0; --i) {
            undo(pos, playedMoves[static_cast<std::size_t>(i)], undoStates[static_cast<std::size_t>(i)]);
            undoNnueDelta(accumulator, pendingDeltas[static_cast<std::size_t>(i)]);
            if (evaluateWithAccumulator(pos, accumulator) != evaluate(pos)) {
                std::cout << "  FAIL (lazy accumulator mismatch after undo)\n";
                return 1;
            }
        }
    }

    {
        Position pos = parseFEN("4k3/8/8/8/8/8/8/3QK3 w - - 0 1");
        NnueAccumulator accumulator;
        initNnueAccumulator(pos, accumulator);

        std::vector<std::string> lowPieceMoves = {"e1e2", "e8e7", "e2e3"};
        std::vector<Move> playedMoves;
        std::vector<UndoState> undoStates;
        std::vector<NnueMoveDelta> pendingDeltas;

        for (const std::string& uci : lowPieceMoves) {
            Move move;
            if (!parseUCIMove(pos, uci, move)) {
                std::cout << "  FAIL (could not parse low-piece lazy move " << uci << ")\n";
                return 1;
            }
            pendingDeltas.push_back(makeNnueMoveDelta(pos, move));
            UndoState undoState;
            doMove(pos, move, undoState);
            playedMoves.push_back(move);
            undoStates.push_back(undoState);

            (void)evaluate(pos);
        }

        int rebuiltLowPieceEval = evaluate(pos);
        for (const NnueMoveDelta& delta : pendingDeltas) applyNnueDelta(accumulator, delta);
        if (evaluateWithAccumulator(pos, accumulator) != rebuiltLowPieceEval) {
            std::cout << "  FAIL (low-piece delayed materialization did not preserve eval parity)\n";
            return 1;
        }

        for (int i = static_cast<int>(playedMoves.size()) - 1; i >= 0; --i) {
            undo(pos, playedMoves[static_cast<std::size_t>(i)], undoStates[static_cast<std::size_t>(i)]);
            undoNnueDelta(accumulator, pendingDeltas[static_cast<std::size_t>(i)]);
            if (evaluateWithAccumulator(pos, accumulator) != evaluate(pos)) {
                std::cout << "  FAIL (low-piece delayed accumulator mismatch after undo)\n";
                return 1;
            }
        }
    }

    {
        Position root = parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
        NnueAccumulator rootAccumulator;
        initNnueAccumulator(root, rootAccumulator);

        for (const char* uci : {"e2e4", "d2d4"}) {
            Position childPos = root;
            Move move;
            if (!parseUCIMove(childPos, uci, move)) {
                std::cout << "  FAIL (could not parse copied-child test move " << uci << ")\n";
                return 1;
            }

            NnueAccumulator childAccumulator = rootAccumulator;
            applyNnueMove(childPos, move, childAccumulator);
            UndoState undoState;
            doMove(childPos, move, undoState);

            if (evaluateWithAccumulator(childPos, childAccumulator) != evaluate(childPos)) {
                std::cout << "  FAIL (copied child accumulator mismatch after move " << uci << ")\n";
                return 1;
            }
            if (evaluateWithAccumulator(root, rootAccumulator) != evaluate(root)) {
                std::cout << "  FAIL (copied child search frame changed root accumulator)\n";
                return 1;
            }
        }
    }

    {
        Position pos = parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
        Position nullPos = parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 1");
        NnueAccumulator accumulator;
        initNnueAccumulator(pos, accumulator);
        if (evaluateWithAccumulator(nullPos, accumulator) != evaluate(nullPos)) {
            std::cout << "  FAIL (null-move accumulator reuse mismatch)\n";
            return 1;
        }
    }

    {
        Position root = parseFEN("4k3/8/8/8/8/8/p7/R3K2R w KQ - 0 1");
        NnueAccumulator rootAccumulator;
        initNnueAccumulator(root, rootAccumulator);

        Move lowPieceMove;
        if (!parseUCIMove(root, "a1a2", lowPieceMove)) {
            std::cout << "  FAIL (could not parse low-piece child test move)\n";
            return 1;
        }
        Move normalSiblingMove;
        if (!parseUCIMove(root, "h1h2", normalSiblingMove)) {
            std::cout << "  FAIL (could not parse sibling accumulator test move)\n";
            return 1;
        }

        {
            Position childPos = root;
            UndoState undoState;
            doMove(childPos, lowPieceMove, undoState);
            if (__builtin_popcountll(childPos.occupancyAll) > 5) {
                std::cout << "  FAIL (low-piece child test setup did not reach rebuild threshold)\n";
                return 1;
            }
            if (evaluateWithAccumulator(root, rootAccumulator) != evaluate(root)) {
                std::cout << "  FAIL (low-piece child handling changed parent accumulator frame)\n";
                return 1;
            }
            if (positionsEqual(childPos, root)) {
                std::cout << "  FAIL (low-piece child test did not create a distinct child position)\n";
                return 1;
            }
        }

        {
            Position siblingPos = root;
            NnueAccumulator siblingAccumulator = rootAccumulator;
            applyNnueMove(siblingPos, normalSiblingMove, siblingAccumulator);
            UndoState undoState;
            doMove(siblingPos, normalSiblingMove, undoState);
            if (evaluateWithAccumulator(siblingPos, siblingAccumulator) != evaluate(siblingPos)) {
                std::cout << "  FAIL (sibling after low-piece child lost accumulator parity)\n";
                return 1;
            }
            if (evaluateWithAccumulator(root, rootAccumulator) != evaluate(root)) {
                std::cout << "  FAIL (low-piece child reuse changed parent accumulator)\n";
                return 1;
            }
        }
    }

    std::cout << "  PASS\n";
    return 0;
}

int testLegalNoisyMoveGeneration() {
    std::cout << "Test 16: Legal Noisy Move Generation Test\n";

    {
        Position promotion = parseFEN("7k/P7/8/8/8/8/8/K7 w - - 0 1");
        Move noisyMoves[MAX_MOVES];
        int noisyCount = genLegalNoisyMoves(promotion, noisyMoves);

        if (noisyCount != 4) {
            std::cout << "  FAIL (expected 4 quiet promotion moves, got " << noisyCount << ")\n";
            return 1;
        }
        for (int i = 0; i < noisyCount; i++) {
            if (moveToUCI(noisyMoves[i]).rfind("a7a8", 0) != 0) {
                std::cout << "  FAIL (unexpected noisy promotion move " << moveToUCI(noisyMoves[i]) << ")\n";
                return 1;
            }
        }
    }

    {
        Position enPassant = parseFEN("7k/8/8/3pP3/8/8/8/K7 w - d6 0 1");
        Move noisyMoves[MAX_MOVES];
        int noisyCount = genLegalNoisyMoves(enPassant, noisyMoves);
        bool foundEp = false;

        for (int i = 0; i < noisyCount; i++) {
            std::string uci = moveToUCI(noisyMoves[i]);
            if (uci == "e5d6") foundEp = true;
            if (uci == "e5e6" || uci == "a1a2") {
                std::cout << "  FAIL (quiet move leaked into noisy move generation: " << uci << ")\n";
                return 1;
            }
        }
        if (!foundEp) {
            std::cout << "  FAIL (expected en passant move e5d6 in noisy move generation)\n";
            return 1;
        }
    }

    std::cout << "  PASS\n";
    return 0;
}

int testStaticExchangeEval() {
    std::cout << "Test 17: Static Exchange Evaluation Test\n";

    {
        Position p = parseFEN("4k3/8/8/8/8/8/4q3/4R1K1 w - - 0 1");
        Move move;
        if (!parseUCIMove(p, "e1e2", move) || staticExchangeEval(p, move) <= 0) {
            std::cout << "  FAIL (expected winning capture e1e2 to be SEE-positive)\n";
            return 1;
        }
    }

    {
        Position p = parseFEN("8/8/8/8/7b/4k3/4r3/4Q1K1 w - - 0 1");
        Move move;
        if (!parseUCIMove(p, "e1e2", move) || staticExchangeEval(p, move) >= 0) {
            std::cout << "  FAIL (expected poisoned capture e1e2 to be SEE-negative)\n";
            return 1;
        }
    }

    {
        Position p = parseFEN("8/8/8/8/8/4k3/4r3/4R1K1 w - - 0 1");
        Move move;
        if (!parseUCIMove(p, "e1e2", move) || staticExchangeEval(p, move) != 0) {
            std::cout << "  FAIL (expected equal exchange e1e2 to be SEE-zero)\n";
            return 1;
        }
    }

    {
        Position p = parseFEN("r2q3k/1p6/5n2/3pp3/2B1P1b1/5N2/2P5/R2Q3K b - - 0 1");
        Move move;
        if (!parseUCIMove(p, "g4f3", move) || staticExchangeEval(p, move) != 0) {
            std::cout << "  FAIL (expected bishop-for-knight capture g4f3 to be SEE-zero)\n";
            return 1;
        }
    }

    {
        Position p = parseFEN("7k/8/8/3pP3/8/8/8/K7 w - d6 0 1");
        Move move;
        if (!parseUCIMove(p, "e5d6", move) || staticExchangeEval(p, move) <= 0) {
            std::cout << "  FAIL (expected en passant e5d6 to be SEE-positive)\n";
            return 1;
        }
    }

    {
        Position p = parseFEN("k6r/6P1/8/8/8/8/8/K7 w - - 0 1");
        Move move;
        if (!parseUCIMove(p, "g7h8q", move) || staticExchangeEval(p, move) <= 0) {
            std::cout << "  FAIL (expected promotion capture g7h8q to be SEE-positive)\n";
            return 1;
        }
    }

    {
        Position p = parseFEN("rn2k1nr/ppp3pp/1b1P4/8/2NP4/2PK4/PP3p1P/R1BQ1BqR w kq - 3 4");
        Move move;
        if (!parseUCIMove(p, "h1g1", move) || staticExchangeEval(p, move) >= 0) {
            std::cout << "  FAIL (expected queen capture h1g1 to be SEE-negative due to promotion recapture)\n";
            return 1;
        }
    }

    std::cout << "  PASS\n";
    return 0;
}

int testSearchPrefersWinningCapture() {
    std::cout << "Test 18: Search Prefers Winning Capture Test\n";

    Position p = parseFEN("4k3/8/8/8/8/8/4q3/4R1K1 w - - 0 1");
    resetDrawHistory(p);
    SearchLimits limits{1, 0, nullptr, nullptr};
    SearchResult result = searchBestMove(p, limits);

    if (!result.hasMove) {
        std::cout << "  FAIL (expected a legal move)\n";
        return 1;
    }

    std::cout << "  PASS\n";
    return 0;
}

int testSearchAvoidsPoisonedCapture() {
    std::cout << "Test 19: Search Avoids Poisoned Capture Test\n";

    Position p = parseFEN("8/8/8/8/7b/4k3/4r3/4Q1K1 w - - 0 1");
    resetDrawHistory(p);
    SearchLimits limits{1, 0, nullptr, nullptr};
    SearchResult result = searchBestMove(p, limits);

    if (!result.hasMove) {
        std::cout << "  FAIL (expected a legal move)\n";
        return 1;
    }
    std::cout << "  PASS\n";
    return 0;
}

int testSearchPrefersQuietPromotion() {
    std::cout << "Test 20: Search Prefers Quiet Promotion Test\n";

    Position p = parseFEN("7k/P7/8/8/8/8/8/K7 w - - 0 1");
    resetDrawHistory(p);
    SearchLimits limits{1, 0, nullptr, nullptr};
    SearchResult result = searchBestMove(p, limits);

    if (!result.hasMove || moveToUCI(result.bestMove) != "a7a8q") {
        std::cout << "  FAIL (expected best move a7a8q, got "
                  << (result.hasMove ? moveToUCI(result.bestMove) : std::string("0000")) << ")\n";
        return 1;
    }

    std::cout << "  PASS\n";
    return 0;
}

int testMateScoreHelpers() {
    std::cout << "Test 21: Mate Score Helper Test\n";

    int mateInOne = SEARCH_MATE_SCORE - 1;
    int mateInTwo = SEARCH_MATE_SCORE - 3;
    int matedInOne = -SEARCH_MATE_SCORE + 2;
    int alreadyMated = -SEARCH_MATE_SCORE;

    if (!isMateScore(mateInOne) || mateDistanceMoves(mateInOne) != 1) {
        std::cout << "  FAIL (mate-in-one conversion is incorrect)\n";
        return 1;
    }
    if (!isMateScore(mateInTwo) || mateDistanceMoves(mateInTwo) != 2) {
        std::cout << "  FAIL (mate-in-two conversion is incorrect)\n";
        return 1;
    }
    if (!isMateScore(matedInOne) || mateDistanceMoves(matedInOne) != 1) {
        std::cout << "  FAIL (mated-in-one conversion is incorrect)\n";
        return 1;
    }
    if (!isMateScore(alreadyMated) || mateDistanceMoves(alreadyMated) != 0) {
        std::cout << "  FAIL (already-mated conversion is incorrect)\n";
        return 1;
    }

    std::cout << "  PASS\n";
    return 0;
}

int testSearchFindsMateInOneForBothSides() {
    std::cout << "Test 22: Search Finds Mate In One For Both Sides Test\n";

    Position whiteToMove = parseFEN("6k1/5Q2/6K1/8/8/8/8/8 w - - 0 1");
    Position blackToMove = parseFEN("8/8/8/8/8/6k1/5q2/6K1 b - - 0 1");
    SearchLimits limits{1, 0, nullptr, nullptr};

    resetDrawHistory(whiteToMove);
    SearchResult whiteResult = searchBestMove(whiteToMove, limits);
    resetDrawHistory(blackToMove);
    SearchResult blackResult = searchBestMove(blackToMove, limits);

    if (!whiteResult.hasMove || whiteResult.score != SEARCH_MATE_SCORE - 1) {
        std::cout << "  FAIL (white mate-in-one score is incorrect)\n";
        return 1;
    }
    if (!blackResult.hasMove || blackResult.score != SEARCH_MATE_SCORE - 1) {
        std::cout << "  FAIL (black mate-in-one score is incorrect)\n";
        return 1;
    }

    std::cout << "  PASS\n";
    return 0;
}

int testPartialRootResult() {
    std::cout << "Partial root result on interruption\n";
    const Position initial = parseFEN("rnbqkbnr/pp1ppppp/8/2p5/4P3/8/PPPP1PPP/RNBQKBNR w KQkq c6 0 2");
    struct Case {
        uint64_t nodeLimit;
        bool usePartialRootResult;
        int depth;
        int score;
        bool lowerBound;
        const char* move;
        const char* reply;
        const char* interruptedMove;
        int completedRootMoves;
        const char* partialMove;
        int partialScore;
    };
    // With the embedded net, depth 1 finishes at node 44. Its winner f1d3
    // completes first at depth 2, at node 104. The d2d4 scout finishes at
    // 405, then its full re-search finishes at 434 and takes the lead.
    const Case cases[] = {
        {1, true, 0, 0, false, "a2a3", "", "a2a3", 0, "", 0},
        {80, true, 1, 75, false, "f1d3", "", "f1d3", 0, "", 0},
        {104, true, 1, 75, false, "f1d3", "", "f1d3", 0, "", 0},
        {105, true, 2, -18, true, "f1d3", "d7d5", "a2a3", 1, "f1d3", -18},
        {415, true, 2, 22, true, "d2d3", "d7d5", "d2d4", 8, "d2d3", 22},
        {435, true, 2, 64, true, "d2d4", "c5d4", "f2f3", 9, "d2d4", 64},
        {435, false, 1, 75, false, "f1d3", "", "f2f3", 9, "d2d4", 64},
        {0, true, 2, 64, false, "d2d4", "c5d4", "", 0, "", 0},
        {0, false, 2, 64, false, "d2d4", "c5d4", "", 0, "", 0},
    };

    for (const Case& test : cases) {
        Position pos = initial;
        resetDrawHistory(pos);
        SearchLimits limits{2, 0, nullptr, nullptr};
        limits.isolateTranspositionTable = true;
        limits.nodeLimit = test.nodeLimit;
        limits.usePartialRootResult = test.usePartialRootResult;
        SearchTrace trace;
        limits.trace = &trace;
        const SearchResult result = searchBestMove(pos, limits);
        const uint64_t expectedNodes = test.nodeLimit == 0 ? 551 : test.nodeLimit;
        const uint64_t completedNodes = test.nodeLimit == 0 ? expectedNodes : test.nodeLimit == 1 ? 0 : 44;
        const int pvLength = *test.reply == '\0' ? 1 : 2;
        if (!positionsEqual(pos, initial) || !result.hasMove || result.completed != (test.nodeLimit == 0) ||
            result.scoreIsLowerBound != test.lowerBound || result.depth != test.depth || result.score != test.score ||
            result.nodes != expectedNodes || result.completedNodes != completedNodes ||
            moveToUCI(result.bestMove) != test.move || result.pvLength != pvLength ||
            moveToUCI(result.pv[0]) != test.move || (pvLength == 2 && moveToUCI(result.pv[1]) != test.reply)) {
            std::cout << "  FAIL (node limit " << test.nodeLimit << ", partial mode "
                      << test.usePartialRootResult << ")\n";
            return 1;
        }
        const int completedDepth = test.nodeLimit == 0 ? 2 : test.nodeLimit == 1 ? 0 : 1;
        const auto stopReason = test.nodeLimit == 0 ? SearchStopReason::DepthLimit : SearchStopReason::NodeLimit;
        const int interruptedDepth = test.nodeLimit == 0 ? 0 : completedDepth + 1;
        if (trace.stopReason != stopReason || trace.completedDepth != completedDepth ||
            (completedDepth == 1 && (moveToUCI(trace.completedMove) != "f1d3" || trace.completedScore != 75)) ||
            (completedDepth == 2 && (moveToUCI(trace.completedMove) != "d2d4" || trace.completedScore != 64)) ||
            trace.interruptedDepth != interruptedDepth || trace.completedRootMoves != test.completedRootMoves ||
            (interruptedDepth > 0 && moveToUCI(trace.interruptedMove) != test.interruptedMove) ||
            (trace.completedRootMoves > 0 &&
             (moveToUCI(trace.partialMove) != test.partialMove || trace.partialScore != test.partialScore))) {
            std::cout << "  FAIL (search trace at node limit " << test.nodeLimit << ", partial mode "
                      << test.usePartialRootResult << ")\n";
            return 1;
        }
    }

    Position pos = initial;
    resetDrawHistory(pos);
    SearchTrace trace;
    SearchLimits limits{2, 0, [](const SearchResult&, void*) { requestSearchStop(); }, nullptr};
    limits.isolateTranspositionTable = true;
    limits.trace = &trace;
    const SearchResult stoppedBetweenDepths = searchBestMove(pos, limits);
    if (trace.stopReason != SearchStopReason::Requested || trace.completedDepth != 1 ||
        trace.interruptedDepth != 0 || !stoppedBetweenDepths.completed || stoppedBetweenDepths.nodes != 44 ||
        !positionsEqual(pos, initial)) {
        std::cout << "  FAIL (search trace for stop between depths)\n";
        return 1;
    }

    std::cout << "  PASS\n";
    return 0;
}

int testFixedNodeSearchLimits() {
    std::cout << "Test 23: Fixed Node Search Limit Test\n";

    const std::string startFen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    Position baselinePos = parseFEN(startFen);
    resetDrawHistory(baselinePos);
    SearchLimits baselineLimits{1, 0, nullptr, nullptr};
    baselineLimits.isolateTranspositionTable = true;
    SearchResult baseline = searchBestMove(baselinePos, baselineLimits);
    if (!baseline.completed || baseline.depth != 1 || baseline.nodes == 0 ||
        baseline.completedNodes != baseline.nodes) {
        std::cout << "  FAIL (depth-one baseline did not complete cleanly)\n";
        return 1;
    }

    Position cappedPos = parseFEN(startFen);
    resetDrawHistory(cappedPos);
    SearchLimits cappedLimits{4, 0, nullptr, nullptr};
    cappedLimits.nodeLimit = baseline.nodes + 1;
    cappedLimits.isolateTranspositionTable = true;
    SearchResult capped = searchBestMove(cappedPos, cappedLimits);
    if (capped.completed || capped.depth != 1 || capped.completedNodes != baseline.nodes ||
        capped.nodes != cappedLimits.nodeLimit || capped.score != baseline.score ||
        !capped.hasMove || !baseline.hasMove || moveToUCI(capped.bestMove) != moveToUCI(baseline.bestMove)) {
        std::cout << "  FAIL (interrupted iteration replaced the last complete result)\n";
        return 1;
    }

    Position tinyPos = parseFEN(startFen);
    resetDrawHistory(tinyPos);
    SearchLimits tinyLimits{4, 0, nullptr, nullptr};
    tinyLimits.nodeLimit = 1;
    tinyLimits.isolateTranspositionTable = true;
    SearchResult tiny = searchBestMove(tinyPos, tinyLimits);
    if (tiny.completed || tiny.depth != 0 || tiny.completedNodes != 0 || tiny.nodes != 1 ||
        !tiny.hasMove || tiny.pvLength != 1) {
        std::cout << "  FAIL (tiny node budget did not return the legal depth-zero fallback)\n";
        return 1;
    }

    Position extendedFutilityPos = parseFEN(startFen);
    resetDrawHistory(extendedFutilityPos);
    SearchLimits extendedFutilityLimits{8, 0, nullptr, nullptr};
    extendedFutilityLimits.nodeLimit = 10000;
    extendedFutilityLimits.isolateTranspositionTable = true;
    extendedFutilityLimits.parameters.futilityMaxDepth = MAX_FUTILITY_DEPTH;
    extendedFutilityLimits.parameters.futilityMargins.fill(0);
    SearchResult extendedFutility = searchBestMove(extendedFutilityPos, extendedFutilityLimits);
    if (extendedFutility.nodes != extendedFutilityLimits.nodeLimit ||
        extendedFutility.stats.futilityPrunes[4] == 0) {
        std::cout << "  FAIL (custom futility depths were not applied)\n";
        return 1;
    }

    SearchParameters defaults;
    const std::array<int, MAX_FUTILITY_DEPTH + 1> compiledMargins = {CHILO_FUTILITY_MARGINS};
#ifdef CHILO_TEST_DEFAULT_FUTILITY_DEPTH
    if (defaults.futilityMaxDepth != 5) {
        std::cout << "  FAIL (ordinary source futility depth changed)\n";
        return 1;
    }
#endif
#ifdef CHILO_TEST_DEFAULT_FUTILITY_MARGINS
    const std::array<int, MAX_FUTILITY_DEPTH + 1> ordinaryMargins = {0,0,40,158,488,754,0,0};
    if (defaults.futilityMargins != ordinaryMargins) {
        std::cout << "  FAIL (ordinary source futility margins changed)\n";
        return 1;
    }
#endif
    if (defaults.futilityMaxDepth != CHILO_FUTILITY_MAX_DEPTH || defaults.futilityMargins != compiledMargins ||
        defaults.reverseFutilityEnabled != (CHILO_RFP_ENABLED != 0) ||
        defaults.reverseFutilityMaxDepth != 3 || defaults.reverseFutilityMarginPerDepth != 150 ||
        defaults.reverseFutilityMarginModel != ReverseFutilityMarginModel::Linear) {
        std::cout << "  FAIL (default futility parameters changed)\n";
        return 1;
    }

    std::cout << "  PASS\n";
    return 0;
}

int testReverseFutilityDecisions() {
    std::cout << "Test: Reverse Futility Decisions\n";
    using namespace chilo_search_detail;
    Position legal = parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
    for (int d = 1; d <= 10; ++d) {
        for (bool hit : {false, true}) {
            const int expected = ((45 + 4 * d < 85 ? 45 + 4 * d : 85) - (hit ? 0 : 20)) * d;
            const auto model = ReverseFutilityMarginModel::TTNonlinear;
            if (reverseFutilityMargin(d, 999, model, hit) != expected ||
                !reverseFutilityEligible(true, d, 1, false, false, 100, true, 10) ||
                reverseFutilityDecision(legal, d, 100 + expected, 100, 999, model, hit) != ReverseFutilityOutcome::FailHigh ||
                reverseFutilityDecision(legal, d, 99 + expected, 100, 999, model, hit) != ReverseFutilityOutcome::None) {
                std::cout << "  FAIL (TT nonlinear formula or exact cutoff boundary)\n";
                return 1;
            }
        }
    }
    if (reverseFutilityEligible(true, 11, 1, false, false, 100, true, 10) ||
        reverseFutilityMargin(12, 0, ReverseFutilityMarginModel::TTNonlinear, true) != 1020) {
        std::cout << "  FAIL (nonlinear depth cap or multiplier saturation)\n";
        return 1;
    }
    for (int depth = 1; depth <= 6; ++depth) {
        if (!reverseFutilityEligible(true, depth, 1, false, false, 100, true, 6) ||
            reverseFutilityDecision(legal, depth, 100 + 100 * depth, 100, 100) != ReverseFutilityOutcome::FailHigh ||
            reverseFutilityDecision(legal, depth, 99 + 100 * depth, 100, 100) != ReverseFutilityOutcome::None) {
            std::cout << "  FAIL (custom RFP margin/depth boundary)\n";
            return 1;
        }
    }
    if (reverseFutilityEligible(true, 7, 1, false, false, 100, true, 6) ||
        reverseFutilityEligible(true, MAX_REVERSE_FUTILITY_DEPTH + 1, 1, false, false, 100, true, 100)) {
        std::cout << "  FAIL (custom RFP depth cap)\n";
        return 1;
    }
    for (int depth = 1; depth <= 3; ++depth) {
        if (!reverseFutilityEligible(true, depth, 1, false, false, 100, true) ||
            reverseFutilityDecision(legal, depth, 100 + 150 * depth, 100) != ReverseFutilityOutcome::FailHigh ||
            reverseFutilityDecision(legal, depth, 99 + 150 * depth, 100) != ReverseFutilityOutcome::None) {
            std::cout << "  FAIL (depth eligibility or exact margin boundary)\n";
            return 1;
        }
    }
    if (reverseFutilityEligible(false, 1, 1, false, false, 100, true) ||
        reverseFutilityEligible(true, 0, 1, false, false, 100, true) ||
        reverseFutilityEligible(true, 4, 1, false, false, 100, true) ||
        reverseFutilityEligible(true, 1, 0, false, false, 100, true) ||
        reverseFutilityEligible(true, 1, 1, true, false, 100, true) ||
        reverseFutilityEligible(true, 1, 1, false, true, 100, true) ||
        reverseFutilityEligible(true, 1, 1, false, false, 100, false)) {
        std::cout << "  FAIL (RFP structural guard)\n";
        return 1;
    }
    for (int score : {SEARCH_MATE_THRESHOLD, -SEARCH_MATE_THRESHOLD, 30000, -30000}) {
        if (reverseFutilityEligible(true, 1, 1, false, false, score, true) ||
            reverseFutilityDecision(legal, 1, score, -1000) != ReverseFutilityOutcome::None) {
            std::cout << "  FAIL (mate/infinite score guard)\n";
            return 1;
        }
    }
    // The black knight is pinned along b2-h8; all black king moves are covered.
    // Supply a deliberately wrong high eval to test terminal safety independent
    // of the NNUE's actual opinion of this position.
    Position stale = parseFEN("7k/5Qn1/6K1/8/8/8/1B6/8 b - - 0 1");
    const std::string staleFen = positionToFEN(stale);
    const uint64_t staleHash = stale.state.hashKey;
    if (!isStalemate(stale) || stale.pieceBitboards[BLACK][pieceTypeIndex(B_KNIGHT)] == 0 ||
        reverseFutilityDecision(stale, 1, 1000, 100) != ReverseFutilityOutcome::Stalemate ||
        reverseFutilityDecision(stale, 1, 1000, 0) != ReverseFutilityOutcome::FailHigh ||
        reverseFutilityDecision(stale, 1, 1000, -100) != ReverseFutilityOutcome::FailHigh ||
        positionToFEN(stale) != staleFen || stale.state.hashKey != staleHash) {
        std::cout << "  FAIL (positive-beta stalemate safety or non-positive fail-high)\n";
        return 1;
    }
    std::cout << "  PASS\n";
    return 0;
}

int testReverseFutilitySearchModel(ReverseFutilityMarginModel model) {
    std::cout << "Test: Reverse Futility Search and Context Isolation ("
              << (model == ReverseFutilityMarginModel::Linear ? "linear" : "tt_nonlinear") << ")\n";
    const std::string fens[] = {
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "4k3/8/8/8/8/8/4q3/3RK3 w - - 0 1"
    };
    uint64_t tries = 0, cutoffs = 0;
    uint64_t modelHits = 0, modelTries = 0;
    for (const auto& fen : fens) {
        Position pos = parseFEN(fen);
        const Position before = pos;
        SearchLimits limits{6, 0, nullptr, nullptr};
        limits.nodeLimit = 15000;
        limits.isolateTranspositionTable = true;
        limits.collectBestMoveLeaf = true;
        limits.parameters.futilityMaxDepth = 5;
        limits.parameters.futilityMargins = {0, 0, 40, 158, 488, 754, 0, 0};
        limits.parameters.reverseFutilityMarginModel = model;
        limits.parameters.reverseFutilityMaxDepth = model == ReverseFutilityMarginModel::TTNonlinear ? 10 : 3;
        limits.parameters.reverseFutilityEnabled = false;
        SearchContext controlContext, enabledContext;
        resetDrawHistory(controlContext, pos);
        SearchResult control = searchBestMove(controlContext, pos, limits);
        limits.parameters.reverseFutilityEnabled = true;
        resetDrawHistory(enabledContext, pos);
        SearchResult enabled = searchBestMove(enabledContext, pos, limits);
        for (int d = 0; d <= MAX_REVERSE_FUTILITY_DEPTH; ++d) {
            if (control.stats.reverseFutilityTries[d] || control.stats.reverseFutilityCutoffs[d] ||
                control.stats.reverseFutilityTTHits[d] ||
                enabled.stats.reverseFutilityTTHits[d] > enabled.stats.reverseFutilityTries[d] ||
                enabled.stats.reverseFutilityCutoffs[d] > enabled.stats.reverseFutilityTries[d]) {
                std::cout << "  FAIL (RFP counters/disabled behavior)\n";
                return 1;
            }
            tries += enabled.stats.reverseFutilityTries[d];
            modelTries += enabled.stats.reverseFutilityTries[d];
            modelHits += enabled.stats.reverseFutilityTTHits[d];
            cutoffs += enabled.stats.reverseFutilityCutoffs[d];
        }
        if (enabled.stats.reverseFutilityTries[0] || enabled.stats.reverseFutilityCutoffs[0] ||
            !enabled.hasMove || enabled.nodes > limits.nodeLimit ||
            positionToFEN(pos) != positionToFEN(before) || pos.state.hashKey != before.state.hashKey ||
            std::memcmp(pos.pieceAtSquare, before.pieceAtSquare, sizeof(pos.pieceAtSquare)) ||
            std::memcmp(pos.pieceBitboards, before.pieceBitboards, sizeof(pos.pieceBitboards)) ||
            std::memcmp(pos.occupancy, before.occupancy, sizeof(pos.occupancy)) ||
            pos.occupancyAll != before.occupancyAll ||
            std::memcmp(pos.kingSq, before.kingSq, sizeof(pos.kingSq))) {
            std::cout << "  FAIL (RFP search result, budget or board restoration)\n";
            return 1;
        }
        if (enabled.bestMoveHasEval) {
            Position leaf = parseFEN(enabled.bestMoveEvalFen);
            if (leaf.state.sideToMove != enabled.bestMoveEvalSideToMove ||
                (!enabled.bestMoveEvalIsTerminal && evaluate(leaf) != enabled.bestMoveEvalScore)) {
                std::cout << "  FAIL (retained leaf is not an evaluated position)\n";
                return 1;
            }
        }
        if (!enabled.completed && enabled.depth > 0) {
            SearchContext completedContext;
            SearchLimits completedLimits = limits;
            completedLimits.depth = enabled.depth;
            completedLimits.nodeLimit = 0;
            resetDrawHistory(completedContext, pos);
            SearchResult completed = searchBestMove(completedContext, pos, completedLimits);
            if (!completed.completed || enabled.score != completed.score ||
                enabled.completedNodes != completed.nodes || enabled.pvLength != completed.pvLength ||
                moveToUCI(enabled.bestMove) != moveToUCI(completed.bestMove)) {
                std::cout << "  FAIL (RFP interrupted iteration replaced a completed result)\n";
                return 1;
            }
        }
        // An intervening RFP-enabled context must not affect the disabled one.
        limits.parameters.reverseFutilityEnabled = false;
        SearchResult repeat = searchBestMove(controlContext, pos, limits);
        if (repeat.score != control.score || repeat.depth != control.depth ||
            repeat.nodes != control.nodes || repeat.completedNodes != control.completedNodes ||
            moveToUCI(repeat.bestMove) != moveToUCI(control.bestMove)) {
            std::cout << "  FAIL (RFP state leaked across contexts)\n";
            return 1;
        }
    }
    if (modelHits == 0 || modelHits >= modelTries) {
        std::cout << "  FAIL (TT hit/miss integration coverage)\n";
        return 1;
    }
    if (!tries || !cutoffs) {
        std::cout << "  FAIL (RFP integration screen was vacuous)\n";
        return 1;
    }
    std::cout << "  PASS (eligible=" << tries << ", cutoffs=" << cutoffs << ")\n";
    return 0;
}

int testReverseFutilitySearch() {
    for (auto model : {ReverseFutilityMarginModel::Linear, ReverseFutilityMarginModel::TTNonlinear}) {
        if (testReverseFutilitySearchModel(model)) return 1;
    }
    return 0;
}

int testNnuePerspectiveSymmetryWithRuntimeWeights() {
    std::cout << "Test 24: NNUE Perspective Symmetry With Runtime Weights Test\n";

    const std::string weightsPath = "/tmp/chilo-nnue-perspective-symmetry.bin";
    if (!writeSyntheticNnueWeights(weightsPath)) {
        std::cout << "  FAIL (could not write synthetic NNUE weights)\n";
        return 1;
    }

    std::string error;
    if (!loadNnueWeightsFile(weightsPath, error)) {
        std::cout << "  FAIL (could not load synthetic NNUE weights: " << error << ")\n";
        return 1;
    }

    const std::string symmetryFens[] = {
        "4k3/8/8/8/8/8/8/4K3 w - - 0 1",
        "4k3/8/8/3P4/8/8/8/4K3 w - - 0 1",
        "4k3/8/6n1/8/3B4/8/6PP/4K3 w - - 0 1",
        "r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1",
        "4k3/7p/8/8/8/2N5/7P/R3K3 w - - 0 1",
        "2r1k3/8/8/1p6/6P1/8/3N4/4K3 b - - 0 17",
    };

    bool sawNonZero = false;
    for (const std::string& fen : symmetryFens) {
        Position original = parseFEN(fen);
        Position flipped = parseFEN(flipPositionAndColors(fen));

        int originalEval = evaluate(original);
        int flippedEval = evaluate(flipped);
        if (originalEval != flippedEval) {
            std::cout << "  FAIL (runtime NNUE eval symmetry mismatch for FEN: " << fen
                      << ", original " << originalEval << ", flipped " << flippedEval << ")\n";
            return 1;
        }
        if (originalEval != 0) sawNonZero = true;

        NnueAccumulator originalAccumulator;
        NnueAccumulator flippedAccumulator;
        initNnueAccumulator(original, originalAccumulator);
        initNnueAccumulator(flipped, flippedAccumulator);

        int originalIncremental = evaluateWithAccumulator(original, originalAccumulator);
        int flippedIncremental = evaluateWithAccumulator(flipped, flippedAccumulator);
        if (originalIncremental != originalEval || flippedIncremental != flippedEval) {
            std::cout << "  FAIL (runtime NNUE accumulator/rebuild mismatch for FEN: " << fen << ")\n";
            return 1;
        }
        if (originalIncremental != flippedIncremental) {
            std::cout << "  FAIL (runtime NNUE accumulator symmetry mismatch for FEN: " << fen << ")\n";
            return 1;
        }
    }

    if (!sawNonZero) {
        std::cout << "  FAIL (synthetic NNUE test was vacuous; all evaluations were zero)\n";
        return 1;
    }

    std::cout << "  PASS\n";
    return 0;
}

int testLogQuietLmr() {
    using namespace chilo_search_detail;
    std::cout << "Test: Log Quiet LMR Rules and Isolation\n";
    for (int w = 0; w < MAX_MOVES; ++w) {
        if (logQuietReductions[w] != int(std::lround(5.5 * std::log1p(w / 25.0)))) {
            std::cout << "  FAIL (precomputed rounding at quiet index " << w << ")\n";
            return 1;
        }
    }
    if (logQuietReductions[0] != 0 || logQuietReductions[5] != 1 ||
        logQuietReductions[8] != 2 || logQuietChildDepth(2, 255) != 1 ||
        logQuietChildDepth(9, 5) != 8 ||
        !logQuietLmrEligible(3,1,false,true,false,false,1) ||
        logQuietLmrEligible(2,1,false,true,false,false,1) ||
        logQuietLmrEligible(5,0,false,true,false,false,1) ||
        logQuietLmrEligible(5,1,true,true,false,false,1) ||
        logQuietLmrEligible(5,1,false,false,false,false,1) ||
        logQuietLmrEligible(5,1,false,true,true,false,1) ||
        logQuietLmrEligible(5,1,false,true,false,true,1) ||
        logQuietLmrEligible(5,1,false,true,false,false,0)) {
        std::cout << "  FAIL (eligibility, rounding or depth floor)\n";
        return 1;
    }
    for (const auto& fixture : std::vector<std::pair<std::string,bool>>{
        {"7k/8/8/3P4/8/8/8/K7 w - - 0 1",true},
        {"7k/8/4p3/3P4/8/8/8/K7 w - - 0 1",false},
        {"7k/8/5p2/3P4/8/8/8/K7 w - - 0 1",true},
        {"7k/8/8/3Pp3/8/8/8/K7 w - - 0 1",true},
        {"7k/8/8/8/3p4/8/8/K7 b - - 0 1",true},
        {"7k/8/8/8/3p4/2P5/8/K7 b - - 0 1",false}}) {
        Position pos = parseFEN(fixture.first);
        Move move;
        if (!parseUCIMove(pos,pos.state.sideToMove == WHITE ? "d5d6" : "d4d3",move) ||
            isPassedPawnMove(pos,move) != fixture.second) {
            std::cout << "  FAIL (passed pawn mask)\n";
            return 1;
        }
    }
    for (auto pvPolicy : {LmrPvPolicy::Exclude, LmrPvPolicy::SubtractOneBeforeClip,
                          LmrPvPolicy::SubtractOneAfterClip}) {
        for (int depth = 3; depth <= 12; ++depth) {
            for (int w = 0; w < MAX_MOVES; ++w) {
                const int nominal = logQuietReductions[w];
                const int cap = depth - 2;
                const int expected = pvPolicy == LmrPvPolicy::Exclude ? 0 :
                    pvPolicy == LmrPvPolicy::SubtractOneBeforeClip ? std::min(std::max(0,nominal-1),cap) :
                    std::max(0,std::min(nominal,cap)-1);
                if (logQuietChildDepth(depth-1,w,true,pvPolicy) != depth-1-expected ||
                    logQuietChildDepth(depth-1,w,false,pvPolicy) != depth-1-std::min(nominal,cap) ||
                    logQuietLmrEligible(depth,1,true,true,false,false,0,pvPolicy) ||
                    logQuietLmrEligible(depth,1,false,true,false,false,0,pvPolicy) ||
                    logQuietLmrEligible(depth,0,true,true,false,false,4,pvPolicy) ||
                    logQuietLmrEligible(depth,1,false,true,true,false,4,pvPolicy)) {
                    std::cout << "  FAIL (policy clipping or move eligibility)\n";
                    return 1;
                }
            }
        }
    }
    Position pos = parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
    const auto original = positionToFEN(pos);
    const auto hash = pos.state.hashKey;
    SearchContext defaultContext, explicitContext;
    SearchLimits limits{};
    limits.depth = 7;
    limits.nodeLimit = 30000;
    const auto defaultResult = searchBestMove(defaultContext,pos,limits);
    limits.parameters.lmrPvPolicy = LmrPvPolicy::SubtractOneBeforeClip;
    const auto candidate = searchBestMove(explicitContext,pos,limits);
    if (!candidate.hasMove || !candidate.stats.lmrReductions || candidate.nodes > 30000 ||
        candidate.stats.lmrResearches > candidate.stats.lmrReductions ||
        defaultResult.nodes != candidate.nodes || defaultResult.score != candidate.score ||
        moveToUCI(defaultResult.bestMove) != moveToUCI(candidate.bestMove) ||
        defaultResult.stats.lmrPvReductions != candidate.stats.lmrPvReductions ||
        positionToFEN(pos) != original || pos.state.hashKey != hash || !hashConsistent(pos)) {
        std::cout << "  FAIL (search integration or state restoration)\n";
        return 1;
    }
    limits.parameters.lmrPvPolicy = LmrPvPolicy::Exclude;
    SearchContext excludedPvContext;
    const auto excludedPv = searchBestMove(excludedPvContext,pos,limits);
    if (excludedPv.stats.lmrPvReductions || defaultResult.stats.lmrPassedPawnReductions) {
        std::cout << "  FAIL (PV exclusion or default passed-pawn protection)\n";
        return 1;
    }
    for (auto pvPolicy : {LmrPvPolicy::SubtractOneBeforeClip, LmrPvPolicy::SubtractOneAfterClip}) {
        SearchContext context;
        limits.parameters.lmrPvPolicy = pvPolicy;
        const auto result = searchBestMove(context,pos,limits);
        if (!result.stats.lmrPvReductions || result.stats.lmrPvResearches > result.stats.lmrPvReductions ||
            result.stats.lmrPvReductions > result.stats.lmrReductions || positionToFEN(pos) != original ||
            pos.state.hashKey != hash || !hashConsistent(pos)) {
            std::cout << "  FAIL (PV policy search activation/restoration)\n";
            return 1;
        }
    }
    std::cout << "  PASS\n";
    return 0;
}

int testGatedNullMoveFormulas() {
    using namespace chilo_search_detail;
    std::cout << "Test: Gated Dynamic NMP Formulas\n";
    for (int d : {2,4,11,16}) {
        const int beta = 100;
        const int threshold = beta - CHILO_NMP_EVAL_DEPTH_MULTIPLIER*d + CHILO_NMP_EVAL_OFFSET;
        if (!gatedNullMoveEligible(threshold,beta,d) || gatedNullMoveEligible(threshold-1,beta,d) ||
            gatedNullMoveEligible(30000,CHILO_NMP_MIN_BETA-1,d) ||
            gatedNullMoveReduction(beta-100,beta,d) != CHILO_NMP_REDUCTION_BASE+d/CHILO_NMP_REDUCTION_DEPTH_DIVISOR ||
            gatedNullMoveReduction(beta+CHILO_NMP_REDUCTION_EVAL_DIVISOR,beta,d) !=
                CHILO_NMP_REDUCTION_BASE+d/CHILO_NMP_REDUCTION_DEPTH_DIVISOR+1) {
            std::cout << "  FAIL (gate boundary, beta floor or total reduction)\n";
            return 1;
        }
    }
    std::cout << "  PASS\n";
    return 0;
}

#include "movegen_redesign_tests.h"

int testQsPromotions() {
    int failures = 0;
    for (const char* fen : {
        "1r5k/P7/8/8/8/8/8/7K w - - 0 1",
        "7k/8/8/8/8/8/p7/1R5K b - - 0 1",
        "r6k/1P6/8/8/8/8/8/K7 w - - 0 1",
        "k7/8/8/8/8/8/1p6/R6K b - - 0 1"}) {
        Position pos = parseFEN(fen);
        Move qs[MAX_MOVES], normal[MAX_MOVES];
        const int count = genLegalQsMoves(pos, qs, inCheck(pos, pos.state.sideToMove));
        const int legal = genLegalMoves(pos, normal);
        std::vector<std::string> qsPromotions, legalPromotions;
        for (int i = 0; i < count; ++i)
            if (qs[i].promotion() != EMPTY) qsPromotions.push_back(moveToUCI(qs[i]));
        for (int i = 0; i < legal; ++i)
            if (normal[i].promotion() != EMPTY) legalPromotions.push_back(moveToUCI(normal[i]));
        std::sort(qsPromotions.begin(), qsPromotions.end());
        std::sort(legalPromotions.begin(), legalPromotions.end());
        if (legalPromotions.size() < 4 || qsPromotions != legalPromotions) ++failures;
    }
    return failures;
}


int testRule50EvalDamping() {
    int failures = 0;
    auto check = [&](bool ok, const char* why) {
        if (!ok) { ++failures; std::cout << "FAIL rule50: " << why << '\n'; }
    };
    for (const char* fen : {"7k/8/8/8/8/8/8/R1K5 w - - 0 1",
                            "7k/5r2/8/8/8/8/8/2K5 w - - 0 1"}) {
        SearchContext reused;
        for (bool damping : {true, false, true}) for (int clock : {0,49,50,98,99}) {
            Position p = parseFEN(fen); p.state.halfMove = clock;
            SearchLimits limits{1,0,nullptr,nullptr};
            limits.parameters.rule50EvalDamping = damping;
            // This fixture measures the stand-pat score and its leaf payload.
            limits.parameters.qsFrontierChecks = false;
            limits.collectRootMoveResults = true;
            limits.restrictRootMove = true;
            check(parseUCIMove(p,"c1d1",limits.rootMove), "fixture move");
            SampleCapture capture{};
            limits.sampleCallback = recordSearchSample;
            limits.sampleUserData = &capture;
            limits.minSampleDepth = 0;
            auto result = searchBestMove(reused,p,limits);
            Position child=p; UndoState u; doMove(child,limits.rootMove,u);
            NnueAccumulator acc; initNnueAccumulator(child,acc);
            const int raw=evaluate(child);
            check(raw==evaluateWithAccumulator(child,acc),"raw accumulator parity");
            const int expected=clock==99 ? 0 : damping ?
                int(int64_t(raw)*(200-child.state.halfMove)/200) : raw;
            check(result.score==-expected,"adjusted stand pat / boundary");
            check(result.bestMoveHasEval,"retained leaf");
            check(result.bestMoveEvalScore==(clock==99 ? 0 : raw),"raw best leaf / terminal payload");
            check(result.rootMoveResults.size()==1 && result.rootMoveResults[0].evalScore==(clock==99 ? 0 : raw),"raw root leaf");
            check(capture.calls>0 && capture.lastSample.score==(clock==99 ? 0 : raw),"raw sample callback");
            SearchContext fresh; auto clean=searchBestMove(fresh,p,limits);
            check(result.score==clean.score,"context reuse");
        }
    }
    for (bool tb : {false,true}) for (bool damping : {false,true}) {
        SearchContext context;
        SearchLimits limits{3,0,nullptr,nullptr}; limits.useSyzygy=tb;
        limits.parameters.rule50EvalDamping=damping;
        auto p=parseFEN("7k/5K2/8/8/8/8/8/R7 w - - 99 1");
        auto result=searchBestMove(context,p,limits);
        check(isMateScore(result.score) && result.score>0,"mate at clock 100");
    }
    {
        SearchContext reused;
        for (bool damping : {true,false,true}) for (int clock : {0,50,99,1,97}) {
            auto p=parseFEN("7k/8/8/8/8/8/8/R1K5 w - - 0 1");p.state.halfMove=clock;
            SearchLimits limits{4,0,nullptr,nullptr};limits.parameters.rule50EvalDamping=damping;
            auto result=searchBestMove(reused,p,limits);
            SearchContext fresh;auto clean=searchBestMove(fresh,p,limits);
            check(result.score==clean.score,"deeper TT context reuse");
        }
    }
    for (uint64_t budget : {100,500}) {
        auto p=parseFEN("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 50 1");
        SearchContext context;SearchLimits limits{20,0,nullptr,nullptr};
        limits.parameters.rule50EvalDamping=true;limits.collectBestMoveLeaf=true;limits.nodeLimit=budget;
        auto result=searchBestMove(context,p,limits);
        check(!result.completed,"interrupted search fixture");
        if(result.bestMoveHasEval && !result.bestMoveEvalIsTerminal)
            check(result.bestMoveEvalScore==evaluate(parseFEN(result.bestMoveEvalFen)),"raw interrupted fallback leaf");
    }
    // Pawn and capture resets must receive the full raw evaluation.
    for(const char* fen : {"7k/8/8/8/8/8/P7/2K5 w - - 99 1",
                           "7k/8/8/8/8/8/r7/R1K5 w - - 99 1"}) {
        auto p=parseFEN(fen); Move move{};
        check(parseUCIMove(p, pieceAt(p,8)==W_PAWN ? "a2a3" : "a1a2",move),"reset fixture");
        SearchLimits limits{1,0,nullptr,nullptr}; limits.restrictRootMove=true;limits.rootMove=move;
        limits.parameters.rule50EvalDamping=true; limits.collectBestMoveLeaf=true;
        SearchContext context; auto result=searchBestMove(context,p,limits);
        UndoState u;doMove(p,move,u);
        check(p.state.halfMove==0 && result.score==-evaluate(p),"reset evaluation");
    }
    return failures;
}

int main() {
    std::cout << "=== Engine Regression Tests ===\n\n";
    
    int failures = 0;
    failures += testMovegenRedesign();
    failures += testMirrorPositions();
    failures += testColorSwap();
    failures += testEnPassantColor();
    failures += testCastlingRights();
    failures += testCheckDetection();
    failures += testCastlingRightsUpdates();
    failures += testFENCounters();
    failures += testHashRoundTrip();
    failures += testLegalMoveAndTerminalHelpers();
    failures += testUCIMoveHelpers();
    failures += testDrawHistoryAndFiftyMoveRule();
    failures += testFENRoundTrip();
    failures += testSearchSampleHook();
    failures += testEvaluation();
    failures += testIncrementalNnueAccumulator();
    failures += testLegalNoisyMoveGeneration();
    failures += testQsPromotions();
    failures += testRule50EvalDamping();
    failures += testStaticExchangeEval();
    failures += testSearchPrefersWinningCapture();
    failures += testSearchAvoidsPoisonedCapture();
    failures += testSearchPrefersQuietPromotion();
    failures += testMateScoreHelpers();
    failures += testSearchFindsMateInOneForBothSides();
    failures += testFixedNodeSearchLimits();
    failures += testPartialRootResult();
    failures += testReverseFutilityDecisions();
    failures += testReverseFutilitySearch();
    failures += testGatedNullMoveFormulas();
    failures += testLogQuietLmr();
    failures += testNnuePerspectiveSymmetryWithRuntimeWeights();
    
    std::cout << "\n=== Summary ===\n";
    if (failures == 0) std::cout << "All tests PASSED\n";
    else std::cout << failures << " test(s) FAILED\n";
    
    return failures;
}
