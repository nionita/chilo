#ifndef CHILO_SEARCH_LMR_H
#define CHILO_SEARCH_LMR_H

#include "engine.h"
#include <algorithm>

namespace chilo_search_detail {
// round(5.5 * ln(1 + w/25)), w = zero-based quiet index. No floating
// point or table initialization in search; regenerate only if the formula changes.
inline constexpr std::array<int, MAX_MOVES> logQuietReductions = {
    0, 0, 0, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 3,
    3, 3, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 4, 4, 4,
    5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6,
    6, 6, 6, 6, 6, 6, 6, 6, 6, 7, 7, 7, 7, 7, 7, 7,
    7, 7, 7, 7, 7, 7, 7, 7, 7, 8, 8, 8, 8, 8, 8, 8,
    8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 9, 9, 9,
    9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9,
    9, 9, 9, 9, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10,
    10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10,
    11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11,
    11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11, 11,
    11, 11, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12,
    12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12,
    12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 13, 13, 13, 13, 13, 13,
    13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13,
    13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13, 13,
};

inline const char* lmrSchemeName(LmrScheme scheme) {
    return scheme == LmrScheme::LogQuiet ? "log_quiet" : "legacy";
}
inline const char* lmrPassedPawnPolicyName(LmrPassedPawnPolicy policy) {
    return policy == LmrPassedPawnPolicy::ExcludeAll ? "exclude_all" : "exclude_rank_6_7";
}
inline const char* lmrPvPolicyName(LmrPvPolicy policy) {
    switch (policy) {
        case LmrPvPolicy::SubtractOneBeforeClip: return "subtract_one_before_clip";
        case LmrPvPolicy::SubtractOneAfterClip: return "subtract_one_after_clip";
        default: return "exclude";
    }
}
inline bool parseLmrPassedPawnPolicy(const std::string& value, LmrPassedPawnPolicy& policy) {
    if (value == "exclude_all") policy = LmrPassedPawnPolicy::ExcludeAll;
    else if (value == "exclude_rank_6_7") policy = LmrPassedPawnPolicy::ExcludeRank67;
    else return false;
    return true;
}
inline bool parseLmrPvPolicy(const std::string& value, LmrPvPolicy& policy) {
    if (value == "exclude") policy = LmrPvPolicy::Exclude;
    else if (value == "subtract_one_before_clip") policy = LmrPvPolicy::SubtractOneBeforeClip;
    else if (value == "subtract_one_after_clip") policy = LmrPvPolicy::SubtractOneAfterClip;
    else return false;
    return true;
}
inline constexpr int relativeDestinationRank(Color side, const Move& move) {
    return side == WHITE ? (move.to() / 8 + 1) : (8 - move.to() / 8);
}
inline constexpr bool logQuietLmrEligible(int depth, int ply, bool isPv,
        bool quiet, bool passedPawn, bool givesCheck, int legalIndex,
        LmrPvPolicy pvPolicy = LmrPvPolicy::Exclude,
        LmrPassedPawnPolicy pawnPolicy = LmrPassedPawnPolicy::ExcludeAll,
        int destinationRank = 0) {
    const bool protectedPawn = passedPawn && (pawnPolicy == LmrPassedPawnPolicy::ExcludeAll ||
                                             destinationRank == 6 || destinationRank == 7);
    // First ordered legal move is always full depth, including PV/check evasions.
    return depth > 2 && ply > 0 && (!isPv || pvPolicy != LmrPvPolicy::Exclude) &&
           quiet && !protectedPawn && !givesCheck && legalIndex > 0;
}

inline constexpr int logQuietChildDepth(int fullChildDepth, int quietIndex,
        bool isPv = false, LmrPvPolicy policy = LmrPvPolicy::Exclude) {
    if (isPv && policy == LmrPvPolicy::Exclude) return fullChildDepth;
    const int cap = std::max(0, fullChildDepth - 1);
    const int nominal = logQuietReductions[quietIndex];
    int reduction = std::min(nominal, cap);
    if (isPv) {
        reduction = policy == LmrPvPolicy::SubtractOneBeforeClip
            ? std::min(std::max(0, nominal - 1), cap) : std::max(0, reduction - 1);
    }
    return fullChildDepth - reduction;
}

inline constexpr auto makePassedPawnMasks() {
    std::array<std::array<uint64_t, 64>, 2> masks{};
    for (int side = 0; side < 2; ++side) {
        for (int sq = 0; sq < 64; ++sq) {
            for (int rank = 0; rank < 8; ++rank) {
                if (side == WHITE ? rank <= (sq >> 3) : rank >= (sq >> 3)) continue;
                for (int file = 0; file < 8; ++file) {
                    if (file >= (sq & 7)-1 && file <= (sq & 7)+1)
                        masks[side][sq] |= uint64_t{1} << (rank*8+file);
                }
            }
        }
    }
    return masks;
}
inline constexpr auto passedPawnMasks = makePassedPawnMasks();

// Inspect the parent position, before making the move. A passed pawn has
// no enemy pawn ahead on its own or adjacent files, at any rank.
inline bool isPassedPawnMove(const Position& pos, const Move& move) {
    const Piece pawn = pos.pieceAtSquare[move.from()];
    if (pawn != W_PAWN && pawn != B_PAWN) return false;
    const Color side = pieceColor(pawn);
    return !(passedPawnMasks[side][move.from()] & pos.pieceBitboards[side ^ 1][0]);
}
} // namespace chilo_search_detail
#endif
