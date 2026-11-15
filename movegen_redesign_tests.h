#ifndef MOVEGEN_REDESIGN_TESTS_H
#define MOVEGEN_REDESIGN_TESTS_H

// Deliberately retain make/check/undo as an independent legality oracle.
inline bool checkLegalGeneration(Position& pos) {
    Position before = pos;
    for (bool noisy : {false, true}) {
        Move pseudo[MAX_MOVES], expected[MAX_MOVES], actual[MAX_MOVES];
        int n = noisy ? genNoisyMoves(pos, pseudo) : genMoves(pos, pseudo);
        int count = 0;
        Color us = pos.state.sideToMove;
        for (int i = 0; i < n; ++i) {
            UndoState saved;
            doMove(pos, pseudo[i], saved);
            if (!representationConsistent(pos)) return false;
            if (!inCheck(pos, us)) expected[count++] = pseudo[i];
            undo(pos, pseudo[i], saved);
            if (!positionsEqual(pos, before)) return false;
        }
        int got = noisy ? genLegalNoisyMoves(pos, actual) : genLegalMoves(pos, actual);
        if (got != count || !positionsEqual(pos, before)) return false;
        for (int i = 0; i < got; ++i) if (actual[i].bits != expected[i].bits) return false;
        if (!noisy && hasAnyLegalMove(pos) != (got != 0)) return false;
    }
    return true;
}

inline uint64_t legalPerft(Position& pos, int depth) {
    if (!depth) return 1;
    Move moves[MAX_MOVES];
    int count = genLegalMoves(pos, moves);
    uint64_t nodes = 0;
    Position before = pos;
    for (int i = 0; i < count; ++i) {
        UndoState saved;
        doMove(pos, moves[i], saved);
        nodes += legalPerft(pos, depth - 1);
        undo(pos, moves[i], saved);
        if (!positionsEqual(pos, before)) return UINT64_MAX;
    }
    return nodes;
}

inline int testMovegenRedesign() {
    std::cout << "Test: Packed moves, legality oracle and restoration\n";
    for (int from = 0; from < 64; ++from) for (int to = 0; to < 64; ++to) {
        for (Piece promo : {EMPTY, W_KNIGHT, W_BISHOP, W_ROOK, W_QUEEN, B_KNIGHT, B_BISHOP, B_ROOK, B_QUEEN}) {
            Move m(from, to, promo, false, false, false);
            if (m.from() != from || m.to() != to || m.promotion() != promo || m.isCastle() || m.isEnPassant() || m.isDoublePush()) return 1;
        }
        for (int kind = 1; kind <= 3; ++kind) {
            Move m(from, to, EMPTY, kind == 2, kind == 3, kind == 1);
            if (m.kind() != kind || m.from() != from || m.to() != to || m.promotion() != EMPTY) return 1;
        }
    }
    struct Fixture { const char* fen; int depth; uint64_t nodes; };
    const Fixture fixtures[] = {
        {"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", 3, 8902},
        {"r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 3, 97862},
        {"8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 3, 2812},
        {"k7/8/8/r4pPK/8/8/8/8 w - f6 0 1", 2, 0}, // EP opens rook attack
        {"k7/8/8/3pP3/4K3/8/8/8 w - d6 0 1", 2, 0}, // EP captures checker
        {"k7/8/8/2Pp4/4K3/8/8/8 w - d6 0 1", 2, 0},
        {"4k3/P6P/8/8/8/8/p6p/4K3 w - - 0 1", 2, 0},
        {"4k3/P6P/8/8/8/8/p6p/4K3 b - - 0 1", 2, 0},
        {"4r1k1/8/8/8/1b6/8/8/4K3 w - - 0 1", 2, 0}, // double check
        {"4r1k1/8/8/8/8/8/4r3/4K3 w - - 0 1", 2, 0}, // defended king capture
        {"r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", 3, 0},
        {"4kr2/8/8/8/8/8/8/R3K2R w KQ - 0 1", 2, 0}
    };
    uint64_t rng = 0x62ab34;
    for (const auto& f : fixtures) {
        Position p = parseFEN(f.fen);
        if (!checkLegalGeneration(p)) { std::cout << "  FAIL " << f.fen << '\n'; return 1; }
        uint64_t reference = perft(p, f.depth), got = legalPerft(p, f.depth);
        if (reference != got || (f.nodes && got != f.nodes)) return 1;
        for (int game = 0; game < 8; ++game) {
            p = parseFEN(f.fen);
            for (int ply = 0; ply < 80; ++ply) {
                if (!checkLegalGeneration(p)) { std::cout << "  FAIL " << positionToFEN(p) << '\n'; return 1; }
                Move moves[MAX_MOVES]; int n = genLegalMoves(p, moves);
                if (!n) break;
                UndoState saved;
                doMove(p, moves[splitmix64(rng) % n], saved);
            }
        }
    }
    // Eight pin directions, including pieces that cannot move along their pin.
    for (int dr = -1; dr <= 1; ++dr) for (int df = -1; df <= 1; ++df) {
        if (!dr && !df) continue;
        for (Piece blocker : {W_PAWN, W_KNIGHT, W_BISHOP, W_ROOK, W_QUEEN}) {
            Position p = parseFEN("7k/8/8/8/3K4/8/8/8 w - - 0 1");
            addPiece(p, (3 + dr) * 8 + 3 + df, blocker);
            addPiece(p, (3 + 2 * dr) * 8 + 3 + 2 * df, dr && df ? B_BISHOP : B_ROOK);
            if (!checkLegalGeneration(p)) return 1;
        }
    }
    std::cout << "  PASS\n";
    return 0;
}
#endif
