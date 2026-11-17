#include "engine.h"

#include <cassert>

namespace {

// Local to one generation call; never maintained incrementally across moves.
struct LegalityContext {
    const Position& pos;
    Color us, them;
    int king;
    uint64_t checkers = 0, pinned = 0, evasion = ~uint64_t(0);

    uint64_t attackers(int sq, uint64_t occ, uint64_t removed = 0) const {
        const auto& t = attackTables();
        const auto& p = pos.pieceBitboards[them];
        return ((p[0] & t.pawnAttackers[them][sq]) |
                (p[1] & t.knight[sq]) | (p[5] & t.king[sq]) |
                ((p[2] | p[4]) & bishopAttacks(sq, occ)) |
                ((p[3] | p[4]) & rookAttacks(sq, occ))) & ~removed;
    }
    explicit LegalityContext(const Position& p)
        : pos(p), us(p.state.sideToMove), them(us == WHITE ? BLACK : WHITE), king(p.kingSq[us]) {
        checkers = attackers(king, p.occupancyAll);
        const auto& t = attackTables();
        uint64_t snipers = (bishopAttacks(king, 0) & (p.pieceBitboards[them][2] | p.pieceBitboards[them][4])) |
                           (rookAttacks(king, 0) & (p.pieceBitboards[them][3] | p.pieceBitboards[them][4]));
        while (snipers) {
            int sq = __builtin_ctzll(snipers); snipers &= snipers - 1;
            uint64_t blockers = t.between[king][sq] & p.occupancyAll;
            if (blockers && !(blockers & (blockers - 1)) && (blockers & p.occupancy[us])) pinned |= blockers;
        }
        if (checkers) {
            int sq = __builtin_ctzll(checkers);
            evasion = (checkers & (checkers - 1)) ? 0 : checkers | t.between[king][sq];
        }
    }
    bool accepts(const Move& m) const {
        uint64_t from = bitAt(m.from()), to = bitAt(m.to());
        if (m.isCastle()) return !checkers; // Path checks are performed by genKingMoves.
        if (m.from() == king) {
            uint64_t occ = (pos.occupancyAll & ~from) | to;
            return !attackers(m.to(), occ, to & pos.occupancy[them]);
        }
        if (checkers & (checkers - 1)) return false;
        if (m.isEnPassant()) {
            uint64_t captured = bitAt(m.to() + (us == WHITE ? -8 : 8));
            uint64_t occ = (pos.occupancyAll & ~(from | captured)) | to;
            return !attackers(king, occ, captured);
        }
        return (to & evasion) && (!(pinned & from) || (attackTables().line[king][m.from()] & to));
    }
};

struct MoveSink {
    Move* moves;
    int count = 0;
    const LegalityContext* legal = nullptr;
    int limit = MAX_MOVES;
    QsPromotionPolicy promotions = QsPromotionPolicy::All;
    bool full() const { return count == limit; }
};

void pushMove(MoveSink& sink, int from, int to, Piece promotion, bool isEnPassant, bool isCastle,
              bool isDoublePush) {
    Move move(from, to, promotion, isEnPassant, isCastle, isDoublePush);
    if (sink.full() || (sink.legal && !sink.legal->accepts(move))) return;
    assert(sink.count < MAX_MOVES);
    sink.moves[sink.count++] = move;
}

int popLsb(uint64_t& bits) {
    assert(bits != 0);
    int sq = __builtin_ctzll(bits);
    bits &= bits - 1;
    return sq;
}

void genPawnMoves(const Position& pos, Color us, MoveSink& sink, bool noisyOnly) {
    uint64_t pawns = pos.pieceBitboards[us][pieceTypeIndex(us == WHITE ? W_PAWN : B_PAWN)];
    const AttackTables& tables = attackTables();
    uint64_t occAll = pos.occupancyAll;
    Color them = us == WHITE ? BLACK : WHITE;
    uint64_t enemyNonKingOcc = pos.occupancy[them] &
                               ~pos.pieceBitboards[them][pieceTypeIndex(them == WHITE ? W_KING : B_KING)];
    while (pawns) {
        if (sink.full()) return;
        int from = popLsb(pawns);
        int to = tables.pawnPush[us][from];
        if (to != -1 && (occAll & bitAt(to)) == 0) {
            if (tables.promotion[us][to]) {
                Piece promos[] = {
                    us == WHITE ? W_QUEEN : B_QUEEN,
                    us == WHITE ? W_ROOK : B_ROOK,
                    us == WHITE ? W_BISHOP : B_BISHOP,
                    us == WHITE ? W_KNIGHT : B_KNIGHT
                };
                for (Piece pr : promos) {
                    pushMove(sink, from, to, pr, false, false, false);
                    if (sink.promotions == QsPromotionPolicy::QueenOnly) break;
                }
            } else if (!noisyOnly) {
                pushMove(sink, from, to, EMPTY, false, false, false);
                int t2 = tables.pawnDoublePush[us][from];
                if (t2 != -1 && (occAll & bitAt(t2)) == 0) {
                    pushMove(sink, from, t2, EMPTY, false, false, true);
                }
            }
        }
        if (sink.full()) return;
        uint64_t attacks = tables.pawnAttackers[us == WHITE ? BLACK : WHITE][from];
        while (attacks && !sink.full()) {
            int cap = popLsb(attacks);
            if (enemyNonKingOcc & bitAt(cap)) {
                if (tables.promotion[us][cap]) {
                    Piece promos[] = {
                        us == WHITE ? W_QUEEN : B_QUEEN,
                        us == WHITE ? W_ROOK : B_ROOK,
                        us == WHITE ? W_BISHOP : B_BISHOP,
                        us == WHITE ? W_KNIGHT : B_KNIGHT
                    };
                    for (Piece pr : promos) {
                        pushMove(sink, from, cap, pr, false, false, false);
                        if (sink.promotions == QsPromotionPolicy::QueenOnly) break;
                    }
                } else {
                    pushMove(sink, from, cap, EMPTY, false, false, false);
                }
            }
            if (pos.state.enPassant != -1 && cap == pos.state.enPassant) pushMove(sink, from, cap, EMPTY, true, false, false);
        }
    }
}

void genKnightMoves(const Position& pos, Color us, MoveSink& sink, bool noisyOnly) {
    uint64_t pieces = pos.pieceBitboards[us][pieceTypeIndex(us == WHITE ? W_KNIGHT : B_KNIGHT)];
    uint64_t ownOcc = pos.occupancy[us];
    Color them = us == WHITE ? BLACK : WHITE;
    uint64_t occAll = pos.occupancyAll;
    uint64_t enemyNonKingOcc = pos.occupancy[them] &
                               ~pos.pieceBitboards[them][pieceTypeIndex(them == WHITE ? W_KING : B_KING)];
    while (pieces) {
        if (sink.full()) return;
        int from = popLsb(pieces);
        uint64_t attacks = attackTables().knight[from] & ~ownOcc;
        uint64_t quietTargets = attacks & ~occAll;
        uint64_t captureTargets = attacks & enemyNonKingOcc;
        if (!noisyOnly) while (quietTargets && !sink.full()) pushMove(sink, from, popLsb(quietTargets), EMPTY, false, false, false);
        while (captureTargets && !sink.full()) pushMove(sink, from, popLsb(captureTargets), EMPTY, false, false, false);
    }
}

void genSlidingMoves(const Position& pos, Color us, uint64_t pieces, bool bishopLike, MoveSink& sink,
                     bool noisyOnly) {
    Color them = us == WHITE ? BLACK : WHITE;
    uint64_t ownOcc = pos.occupancy[us];
    uint64_t enemyNonKingOcc = pos.occupancy[them] &
                               ~pos.pieceBitboards[them][pieceTypeIndex(them == WHITE ? W_KING : B_KING)];
    while (pieces) {
        if (sink.full()) return;
        int from = popLsb(pieces);
        uint64_t attacks = bishopLike ? bishopAttacks(from, pos.occupancyAll) : rookAttacks(from, pos.occupancyAll);
        uint64_t quietTargets = attacks & ~pos.occupancyAll;
        uint64_t captureTargets = attacks & enemyNonKingOcc & ~ownOcc;
        if (!noisyOnly) while (quietTargets && !sink.full()) pushMove(sink, from, popLsb(quietTargets), EMPTY, false, false, false);
        while (captureTargets && !sink.full()) pushMove(sink, from, popLsb(captureTargets), EMPTY, false, false, false);
    }
}

void genKingMoves(const Position& pos, Color us, MoveSink& sink, bool noisyOnly) {
    if (sink.full()) return;
    int from = pos.kingSq[us];
    Color them = us == WHITE ? BLACK : WHITE;
    uint64_t attacks = attackTables().king[from] & ~pos.occupancy[us];
    uint64_t quietTargets = attacks & ~pos.occupancyAll;
    uint64_t captureTargets = attacks & (pos.occupancy[them] &
                                         ~pos.pieceBitboards[them][pieceTypeIndex(them == WHITE ? W_KING : B_KING)]);
    if (!noisyOnly) while (quietTargets && !sink.full()) pushMove(sink, from, popLsb(quietTargets), EMPTY, false, false, false);
    while (captureTargets && !sink.full()) pushMove(sink, from, popLsb(captureTargets), EMPTY, false, false, false);
    if (noisyOnly || sink.full()) return;

    int fr = R(from), fc = F(from);
    int kr = us == WHITE ? 0 : 7, ki = us == WHITE ? 0 : 2, qi = us == WHITE ? 1 : 3;
    uint64_t rookBitboard = pos.pieceBitboards[us][pieceTypeIndex(us == WHITE ? W_ROOK : B_ROOK)];
    if (fr == kr && fc == 4 && (pos.state.castlingRights & (1u << (ki))) && (rookBitboard & bitAt(kr * 8 + 7))) {
        if ((pos.occupancyAll & (bitAt(kr * 8 + 5) | bitAt(kr * 8 + 6))) == 0) {
            if (!attacked(pos, kr * 8 + 4, them) && !attacked(pos, kr * 8 + 5, them) && !attacked(pos, kr * 8 + 6, them)) {
                pushMove(sink, from, kr * 8 + 6, EMPTY, false, true, false);
            }
        }
    }
    if (fr == kr && fc == 4 && (pos.state.castlingRights & (1u << (qi))) && (rookBitboard & bitAt(kr * 8 + 0))) {
        if ((pos.occupancyAll & (bitAt(kr * 8 + 1) | bitAt(kr * 8 + 2) | bitAt(kr * 8 + 3))) == 0) {
            if (!attacked(pos, kr * 8 + 4, them) && !attacked(pos, kr * 8 + 3, them) && !attacked(pos, kr * 8 + 2, them)) {
                pushMove(sink, from, kr * 8 + 2, EMPTY, false, true, false);
            }
        }
    }
}

int genPseudoMoves(const Position& pos, Move* moves, bool noisyOnly, const LegalityContext* legal = nullptr, int limit = MAX_MOVES, QsPromotionPolicy promotions = QsPromotionPolicy::All) {
    MoveSink sink{moves, 0, legal, limit, promotions};
    Color us = pos.state.sideToMove;

    if (legal && (legal->checkers & (legal->checkers - 1))) {
        genKingMoves(pos, us, sink, noisyOnly);
        return sink.count;
    }
    genPawnMoves(pos, us, sink, noisyOnly);
    if (sink.full()) return sink.count;
    genKnightMoves(pos, us, sink, noisyOnly);

    uint64_t bishops = pos.pieceBitboards[us][pieceTypeIndex(us == WHITE ? W_BISHOP : B_BISHOP)];
    uint64_t rooks = pos.pieceBitboards[us][pieceTypeIndex(us == WHITE ? W_ROOK : B_ROOK)];
    uint64_t queens = pos.pieceBitboards[us][pieceTypeIndex(us == WHITE ? W_QUEEN : B_QUEEN)];

    if (sink.full()) return sink.count;
    genSlidingMoves(pos, us, bishops, true, sink, noisyOnly);
    if (sink.full()) return sink.count;
    genSlidingMoves(pos, us, rooks, false, sink, noisyOnly);
    if (sink.full()) return sink.count;
    genSlidingMoves(pos, us, queens, true, sink, noisyOnly);
    if (sink.full()) return sink.count;
    genSlidingMoves(pos, us, queens, false, sink, noisyOnly);

    genKingMoves(pos, us, sink, noisyOnly);

    return sink.count;
}

int genLegalPseudoMoves(const Position& pos, Move* moves, bool noisyOnly, int limit = MAX_MOVES) {
    LegalityContext legal(pos);
    return genPseudoMoves(pos, moves, noisyOnly, &legal, limit);
}

}  // namespace

int genMoves(const Position& pos, Move* moves) {
    return genPseudoMoves(pos, moves, false);
}

int genNoisyMoves(const Position& pos, Move* moves) {
    return genPseudoMoves(pos, moves, true);
}

int genLegalMoves(const Position& pos, Move* moves) {
    return genLegalPseudoMoves(pos, moves, false);
}

int genLegalNoisyMoves(const Position& pos, Move* moves) {
    return genLegalPseudoMoves(pos, moves, true);
}

int genLegalQsMoves(const Position& pos, Move* moves, bool inCheck, QsPromotionPolicy policy) {
    LegalityContext legal(pos);
    return genPseudoMoves(pos, moves, !inCheck, &legal, MAX_MOVES, policy);
}

bool hasAnyLegalMove(const Position& pos) {
    Move legalMoves[MAX_MOVES];
    return genLegalPseudoMoves(pos, legalMoves, false, 1) > 0;
}

bool isCheckmate(const Position& pos) {
    return inCheck(pos, pos.state.sideToMove) && !hasAnyLegalMove(pos);
}

bool isStalemate(const Position& pos) {
    return !inCheck(pos, pos.state.sideToMove) && !hasAnyLegalMove(pos);
}

bool parseUCIMove(const Position& pos, const std::string& uci, Move& outMove) {
    Move legalMoves[MAX_MOVES];
    int moveCount = genLegalMoves(pos, legalMoves);
    for (int i = 0; i < moveCount; i++) {
        if (moveToUCI(legalMoves[i]) == uci) {
            outMove = legalMoves[i];
            return true;
        }
    }
    return false;
}

bool applyUCIMove(Position& pos, const std::string& uci) {
    Move mv;
    if (!parseUCIMove(pos, uci, mv)) return false;
    UndoState undoState;
    doMove(pos, mv, undoState);
    return true;
}
