#ifndef CHILO_SEARCH_PRUNING_H
#define CHILO_SEARCH_PRUNING_H

// Internal, evaluator-independent decisions shared by search and focused tests.
#include "engine.h"

namespace chilo_search_detail {

inline bool reverseFutilityEligible(bool enabled, int depth, int ply, bool isPv,
                                   bool inCheckNow, int beta, bool nonPawnMaterial,
                                   int maxDepth = DEFAULT_REVERSE_FUTILITY_DEPTH) {
    return enabled && ply > 0 && !isPv && !inCheckNow && nonPawnMaterial &&
           depth >= 1 && depth <= maxDepth && depth <= MAX_REVERSE_FUTILITY_DEPTH && !isMateScore(beta);
}

enum class ReverseFutilityOutcome { None, FailHigh, Stalemate };

// Call only at an eligible node. Legality work is delayed until a positive-beta
// cutoff would otherwise happen; a draw is already a fail-high for beta <= 0.
inline ReverseFutilityOutcome reverseFutilityDecision(const Position& pos, int depth,
                                                      int staticEval, int beta,
                                                      int marginPerDepth = REVERSE_FUTILITY_MARGIN_PER_DEPTH) {
    if (isMateScore(staticEval) ||
        static_cast<int64_t>(staticEval) - static_cast<int64_t>(marginPerDepth) * depth < beta) {
        return ReverseFutilityOutcome::None;
    }
    if (beta > 0 && !hasAnyLegalMove(pos)) return ReverseFutilityOutcome::Stalemate;
    return ReverseFutilityOutcome::FailHigh;
}

}  // namespace chilo_search_detail

#endif
