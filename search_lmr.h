#ifndef CHILO_SEARCH_LMR_H
#define CHILO_SEARCH_LMR_H

#include "engine.h"
#include <algorithm>
#include <cmath>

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

using LogQuietReductionRow = std::array<int, MAX_MOVES>;

inline bool validLmrDepthScaling(LmrDepthScaling scaling) {
    return std::isfinite(scaling.coefficient) && scaling.coefficient >= 0 &&
           std::isfinite(scaling.anchor) && scaling.anchor > 0;
}

class LogQuietDepthReductions {
public:
    explicit LogQuietDepthReductions(LmrDepthScaling scaling) : anchor(scaling.anchor) {
        std::array<double, MAX_MOVES> moveTerms{};
        for (int w = 1; w < MAX_MOVES; ++w)
            moveTerms[w] = 5.5 * std::log1p(w / 25.0);
        for (int d = 1; d <= MAX_SEARCH_DEPTH; ++d) {
            if (d <= anchor) continue;
            const double logRatio = std::log2(double(d)) - std::log2(anchor);
            const double multiplier = 1.0 + scaling.coefficient * logRatio;
            auto& row = table[d];
            // Clipping and the PV adjustment make higher nominal values
            // equivalent. Saturate before rounding even for a huge input.
            constexpr double maxNominal = MAX_SEARCH_DEPTH + 1.0;
            for (int w = 1; w < MAX_MOVES; ++w)
                row[w] = static_cast<int>(std::lround(std::min(maxNominal, moveTerms[w] * multiplier)));
        }
    }

    const LogQuietReductionRow& atDepth(int depth) const {
        return depth <= anchor ? logQuietReductions : table[depth];
    }

private:
    double anchor;
    std::array<LogQuietReductionRow, MAX_SEARCH_DEPTH + 1> table{};
};

inline constexpr char LMR_PV_POLICY[] = "subtract_one_before_clip";

inline constexpr bool logQuietLmrEligible(int depth, int ply, bool quiet,
        bool passedPawn, bool givesCheck, int legalIndex) {
    // First ordered legal move is always full depth, including PV/check evasions.
    return depth > 2 && ply > 0 && quiet && !passedPawn && !givesCheck && legalIndex > 0;
}

inline constexpr int logQuietChildDepthFromNominal(int fullChildDepth, int nominal, bool isPv) {
    const int cap = std::max(0, fullChildDepth - 1);
    const int reduction = isPv ? std::max(0, nominal - 1) : nominal;
    return fullChildDepth - std::min(reduction, cap);
}

inline constexpr int logQuietChildDepth(int fullChildDepth, int quietIndex, bool isPv = false) {
    return logQuietChildDepthFromNominal(fullChildDepth, logQuietReductions[quietIndex], isPv);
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
