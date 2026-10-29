#ifndef CHILO_SEARCH_PRUNING_H
#define CHILO_SEARCH_PRUNING_H

// Internal, evaluator-independent decisions shared by search and focused tests.
#include "engine.h"

namespace chilo_search_detail {

#ifndef CHILO_RFP_NONLINEAR_BASE
#define CHILO_RFP_NONLINEAR_BASE 45
#endif
#ifndef CHILO_RFP_NONLINEAR_CAP
#define CHILO_RFP_NONLINEAR_CAP 85
#endif
static_assert(CHILO_RFP_NONLINEAR_BASE >= 20 &&
              CHILO_RFP_NONLINEAR_CAP >= CHILO_RFP_NONLINEAR_BASE &&
              CHILO_RFP_NONLINEAR_CAP <= 1000000,
              "RFP nonlinear constants require 20 <= base <= cap <= 1000000");

inline bool reverseFutilityEligible(bool enabled, int depth, int ply, bool isPv,
                                   bool inCheckNow, int beta, bool nonPawnMaterial,
                                   int maxDepth = DEFAULT_REVERSE_FUTILITY_DEPTH) {
    return enabled && ply > 0 && !isPv && !inCheckNow && nonPawnMaterial &&
           depth >= 1 && depth <= maxDepth && depth <= MAX_REVERSE_FUTILITY_DEPTH && !isMateScore(beta);
}

enum class ReverseFutilityOutcome { None, FailHigh, Stalemate };

inline constexpr int64_t reverseFutilityMargin(int depth, int marginPerDepth,
                                    ReverseFutilityMarginModel model, bool ttHit) {
    if (model == ReverseFutilityMarginModel::TTNonlinear) {
        // Simplified Stockfish shape: no improving/opponent/correction terms.
        const int growing = CHILO_RFP_NONLINEAR_BASE + 4 * depth;
        const int multiplier = (growing < CHILO_RFP_NONLINEAR_CAP ? growing : CHILO_RFP_NONLINEAR_CAP)
                             - (ttHit ? 0 : 20);
        return static_cast<int64_t>(multiplier) * depth;
    }
    return static_cast<int64_t>(marginPerDepth) * depth;
}

// Call only at an eligible node. Legality work is delayed until a positive-beta
// cutoff would otherwise happen; a draw is already a fail-high for beta <= 0.
inline ReverseFutilityOutcome reverseFutilityDecision(const Position& pos, int depth,
                                                      int staticEval, int beta,
                                                      int marginPerDepth = REVERSE_FUTILITY_MARGIN_PER_DEPTH,
                                                      ReverseFutilityMarginModel model = ReverseFutilityMarginModel::Linear,
                                                      bool ttHit = false) {
    if (isMateScore(staticEval) ||
        static_cast<int64_t>(staticEval) - reverseFutilityMargin(depth, marginPerDepth, model, ttHit) < beta) {
        return ReverseFutilityOutcome::None;
    }
    if (beta > 0 && !hasAnyLegalMove(pos)) return ReverseFutilityOutcome::Stalemate;
    return ReverseFutilityOutcome::FailHigh;
}

}  // namespace chilo_search_detail

#endif
