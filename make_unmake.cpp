#include "engine.h"

#include <cassert>

void doMove(Position& pos, const Move& mv, UndoState& undo) {
    assert(mv.from() >= 0 && mv.from() < 64);
    assert(mv.to() >= 0 && mv.to() < 64);
    assert(pieceAt(pos, mv.from()) != EMPTY);

    Piece pc = pieceAt(pos, mv.from());
    undo.captured = pieceAt(pos, mv.to());
    undo.state = pos.state;

    pos.state.hashKey ^= castlingHash(undo.state.castlingRights);
    pos.state.hashKey ^= enPassantHash(undo.state.enPassant);

    if (undo.captured != EMPTY) {
        clearCastlingForSquare(pos, mv.to());
        removePiece(pos, mv.to());
    }
    if (mv.isEnPassant()) {
        int epR = R(mv.to());
        int capR = pos.state.sideToMove == WHITE ? epR - 1 : epR + 1;
        int capSq = capR * 8 + F(mv.to());
        assert(hasPiece(pos, capSq, W_PAWN) || hasPiece(pos, capSq, B_PAWN));
        removePiece(pos, capSq);
    }

    if (pc == W_KING) {
        pos.state.castlingRights &= ~(1u << 0);
        pos.state.castlingRights &= ~(1u << 1);
    } else if (pc == B_KING) {
        pos.state.castlingRights &= ~(1u << 2);
        pos.state.castlingRights &= ~(1u << 3);
    } else if (pc == W_ROOK || pc == B_ROOK) {
        clearCastlingForSquare(pos, mv.from());
    }

    movePiece(pos, mv.from(), mv.to());

    if (mv.promotion() != EMPTY) {
        assert((mv.promotion() >= W_PAWN && mv.promotion() <= W_KING) ||
               (mv.promotion() >= B_PAWN && mv.promotion() <= B_KING));
        removePiece(pos, mv.to());
        addPiece(pos, mv.to(), mv.promotion());
    }

    if (mv.isCastle()) {
        int rr = R(mv.to());
        if (F(mv.to()) == 6) {
            assert(hasPiece(pos, rr * 8 + 7, rr == 0 ? W_ROOK : B_ROOK));
            movePiece(pos, rr * 8 + 7, rr * 8 + 5);
        } else if (F(mv.to()) == 2) {
            assert(hasPiece(pos, rr * 8 + 0, rr == 0 ? W_ROOK : B_ROOK));
            movePiece(pos, rr * 8 + 0, rr * 8 + 3);
        }
    }

    pos.state.enPassant = -1;
    if (mv.isDoublePush()) {
        int epR = pos.state.sideToMove == WHITE ? R(mv.from()) + 1 : R(mv.from()) - 1;
        pos.state.enPassant = epR * 8 + F(mv.from());
    }
    if (pt(pc) == 1 || undo.captured != EMPTY || mv.isEnPassant()) pos.state.halfMove = 0;
    else pos.state.halfMove++;
    pos.state.sideToMove = pos.state.sideToMove == WHITE ? BLACK : WHITE;
    if (pos.state.sideToMove == WHITE) pos.state.fullMove++;
    pos.state.hashKey ^= castlingHash(packCastling(pos));
    pos.state.hashKey ^= enPassantHash(pos.state.enPassant);
    pos.state.hashKey ^= sideToMoveHash();
#ifdef CHESS_VALIDATE_STATE
    assert(representationConsistent(pos));
#endif
}

void undo(Position& pos, const Move& mv, const UndoState& undoState) {
    assert(mv.from() >= 0 && mv.from() < 64);
    assert(mv.to() >= 0 && mv.to() < 64);

    pos.state = undoState.state;

    if (mv.isCastle()) {
        int rr = R(mv.to());
        if (F(mv.to()) == 6) {
            assert(hasPiece(pos, rr * 8 + 5, W_ROOK) || hasPiece(pos, rr * 8 + 5, B_ROOK));
            movePiece<false>(pos, rr * 8 + 5, rr * 8 + 7);
        } else if (F(mv.to()) == 2) {
            assert(hasPiece(pos, rr * 8 + 3, W_ROOK) || hasPiece(pos, rr * 8 + 3, B_ROOK));
            movePiece<false>(pos, rr * 8 + 3, rr * 8 + 0);
        }
    }

    if (mv.promotion() != EMPTY) {
        removePiece<false>(pos, mv.to());
        addPiece<false>(pos, mv.to(), pos.state.sideToMove == WHITE ? W_PAWN : B_PAWN);
    }

    movePiece<false>(pos, mv.to(), mv.from());

    if (mv.isEnPassant()) {
        int epR = R(mv.to());
        int capR = pos.state.sideToMove == WHITE ? epR - 1 : epR + 1;
        int capSq = capR * 8 + F(mv.to());
        Piece restoredPawn = pos.state.sideToMove == WHITE ? B_PAWN : W_PAWN;
        assert(pieceAt(pos, capSq) == EMPTY);
        addPiece<false>(pos, capSq, restoredPawn);
    } else if (undoState.captured != EMPTY) {
        assert(pieceAt(pos, mv.to()) == EMPTY);
        addPiece<false>(pos, mv.to(), undoState.captured);
    }
#ifdef CHESS_VALIDATE_STATE
    assert(representationConsistent(pos));
#endif
}
