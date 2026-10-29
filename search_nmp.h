#ifndef CHILO_SEARCH_NMP_H
#define CHILO_SEARCH_NMP_H

#include <algorithm>
#include <cstdint>

// Opt-in port of gated-dynamic-nmp/61dc6ac. Legacy NMP remains the default.
#ifndef CHILO_NMP_GATED_DYNAMIC
#define CHILO_NMP_GATED_DYNAMIC 0
#endif
#ifndef CHILO_NMP_MIN_BETA
#define CHILO_NMP_MIN_BETA -2000
#endif
#ifndef CHILO_NMP_EVAL_DEPTH_MULTIPLIER
#define CHILO_NMP_EVAL_DEPTH_MULTIPLIER 10
#endif
#ifndef CHILO_NMP_EVAL_OFFSET
#define CHILO_NMP_EVAL_OFFSET 400
#endif
#ifndef CHILO_NMP_REDUCTION_BASE
#define CHILO_NMP_REDUCTION_BASE 3
#endif
#ifndef CHILO_NMP_REDUCTION_DEPTH_DIVISOR
#define CHILO_NMP_REDUCTION_DEPTH_DIVISOR 4
#endif
#ifndef CHILO_NMP_REDUCTION_EVAL_DIVISOR
#define CHILO_NMP_REDUCTION_EVAL_DIVISOR 512
#endif

static_assert(CHILO_NMP_GATED_DYNAMIC == 0 || CHILO_NMP_GATED_DYNAMIC == 1,
              "CHILO_NMP_GATED_DYNAMIC must be 0 or 1");
static_assert(CHILO_NMP_REDUCTION_BASE > 0 && CHILO_NMP_REDUCTION_BASE <= 64,
              "NMP reduction base must be in 1..64");
static_assert(CHILO_NMP_REDUCTION_DEPTH_DIVISOR > 0 && CHILO_NMP_REDUCTION_EVAL_DIVISOR > 0,
              "NMP divisors must be positive");
static_assert(CHILO_NMP_EVAL_DEPTH_MULTIPLIER >= 0 && CHILO_NMP_EVAL_DEPTH_MULTIPLIER <= 1000000,
              "NMP gate depth multiplier out of range");
static_assert(CHILO_NMP_EVAL_OFFSET >= -1000000 && CHILO_NMP_EVAL_OFFSET <= 1000000,
              "NMP gate offset out of range");

namespace chilo_search_detail {
inline constexpr bool gatedNullMoveEligible(int staticEval, int beta, int depth) {
    return beta >= CHILO_NMP_MIN_BETA && static_cast<int64_t>(staticEval) >=
        static_cast<int64_t>(beta) - static_cast<int64_t>(CHILO_NMP_EVAL_DEPTH_MULTIPLIER) * depth
        + CHILO_NMP_EVAL_OFFSET;
}

// Total reduction INCLUDING the null ply: child depth is d-R, not d-1-R.
inline constexpr int gatedNullMoveReduction(int staticEval, int beta, int depth) {
    return CHILO_NMP_REDUCTION_BASE + depth / CHILO_NMP_REDUCTION_DEPTH_DIVISOR
        + static_cast<int>(std::max((static_cast<int64_t>(staticEval) - beta)
                                   / CHILO_NMP_REDUCTION_EVAL_DIVISOR, int64_t{0}));
}
} // namespace chilo_search_detail

#endif
