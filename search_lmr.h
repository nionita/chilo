#ifndef CHILO_SEARCH_LMR_H
#define CHILO_SEARCH_LMR_H

#include "engine.h"
#include <algorithm>
#include <cmath>

#ifndef CHILO_LMR_DEPTH_SCALING
#define CHILO_LMR_DEPTH_SCALING 0
#endif
static_assert(CHILO_LMR_DEPTH_SCALING == 0 || CHILO_LMR_DEPTH_SCALING == 1);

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

#if CHILO_LMR_DEPTH_SCALING
inline constexpr int logQuietDepthAnchor = 8;

// One lookup in search. Apply the depth multiplier to the unrounded move
// term and round only once, so the depth term scales smoothly with move order.
inline const auto logQuietDepthReductions = [] {
    std::array<std::array<int, MAX_MOVES>, MAX_SEARCH_DEPTH - logQuietDepthAnchor> table{};
    std::array<double, MAX_MOVES> moveTerms{};
    for (int w = 0; w < MAX_MOVES; ++w)
        moveTerms[w] = 5.5 * std::log1p(w / 25.0);
    for (int depth = logQuietDepthAnchor + 1; depth <= MAX_SEARCH_DEPTH; ++depth) {
        const double multiplier = 1.0 + 0.25 * std::log2(double(depth) / logQuietDepthAnchor);
        auto& row = table[depth - logQuietDepthAnchor - 1];
        for (int w = 0; w < MAX_MOVES; ++w)
            row[w] = static_cast<int>(std::lround(moveTerms[w] * multiplier));
    }
    return table;
}();
#endif

inline constexpr int logQuietNominalReduction([[maybe_unused]] int depth, int quietIndex) {
#if CHILO_LMR_DEPTH_SCALING
    if (depth > logQuietDepthAnchor)
        return logQuietDepthReductions[depth - logQuietDepthAnchor - 1][quietIndex];
#endif
    return logQuietReductions[quietIndex];
}

inline const char* lmrPvPolicyName(LmrPvPolicy policy) {
    switch (policy) {
        case LmrPvPolicy::SubtractOneBeforeClip: return "subtract_one_before_clip";
        case LmrPvPolicy::SubtractOneAfterClip: return "subtract_one_after_clip";
        default: return "exclude";
    }
}
inline bool parseLmrPvPolicy(const std::string& value, LmrPvPolicy& policy) {
    if (value == "exclude") policy = LmrPvPolicy::Exclude;
    else if (value == "subtract_one_before_clip") policy = LmrPvPolicy::SubtractOneBeforeClip;
    else if (value == "subtract_one_after_clip") policy = LmrPvPolicy::SubtractOneAfterClip;
    else return false;
    return true;
}
inline constexpr bool logQuietLmrEligible(int depth, int ply, bool isPv,
        bool quiet, bool passedPawn, bool givesCheck, int legalIndex,
        LmrPvPolicy pvPolicy = LmrPvPolicy::Exclude) {
    // First ordered legal move is always full depth, including PV/check evasions.
    return depth > 2 && ply > 0 && (!isPv || pvPolicy != LmrPvPolicy::Exclude) &&
           quiet && !passedPawn && !givesCheck && legalIndex > 0;
}

inline constexpr int logQuietChildDepth(int fullChildDepth, int quietIndex,
        bool isPv = false, LmrPvPolicy policy = LmrPvPolicy::Exclude) {
    if (isPv && policy == LmrPvPolicy::Exclude) return fullChildDepth;
    const int cap = std::max(0, fullChildDepth - 1);
    const int nominal = logQuietNominalReduction(fullChildDepth + 1, quietIndex);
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
