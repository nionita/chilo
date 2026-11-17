# Selectable fifty-move evaluation damping

Approved experiment based on `exp/syzygy-wdl` at `6742849`; implementation
and evidence stay on `exp/rule50-eval-damping`, without integration or adoption.

`SearchParameters::rule50EvalDamping` defaults to false. When enabled, search
uses `raw * (200 - clamp(halfMove, 0, 100)) / 200`, with an int64 intermediate
and truncation toward zero, before the Syzygy static-score clamp. The fixed
divisor is 200: clock 50 retains 75%, clock 99 retains 50.5%. Normal terminal
handling applies at 100; mate takes precedence over the fifty-move draw in
both alpha-beta and QS. Existing null-move clock updates are preserved.

All search static evaluations (stand-pat, futility/RFP and gated NMP) share
this path. Mate values and tablebase outcome bounds bypass it. Evaluation
inference remains raw. Retained nonterminal leaf scores are rebuilt directly
from the leaf position, including stop paths, and flow unchanged into root
leaf details and callbacks. This deliberately adds raw inference only when
retaining a leaf; search and root-move scores remain adjusted. Terminal
payloads and invalid tablebase/TT leaf payloads retain their existing meaning.
No adjusted-score division or CSV/filtering changes are used.

Damping enables clock-sensitive TT keys even without Syzygy. A setting change
clears TT and heuristics per context. UCI selection also stops the worker and
clears cached state:

```text
setoption name Rule50EvalDamping value true
```

Training uses `--rule50-eval-damping`; the setting is written to the training
metadata sidecar. Selfplay match players accept a boolean
`parameters.rule50_eval_damping`. Search profiles accept the optional boolean
`search.rule50_eval_damping`; timed preparation emits the UCI option and fixed
node preparation emits the per-player parameter. Explicit settings enter the
frozen config/profile fingerprints and changed settings reject unchanged-run
resume. Omission remains disabled and preserves historical effective configs.

Verification covers raw scalar/accumulator parity, signed stand-pat scores,
clock boundaries, pawn/capture resets, callback/root leaf labels, interrupted
search retention, reused/fresh contexts across clocks/settings with real WDL
enabled and disabled, UCI validation, training CSV raw labels/metadata,
per-player match contracts and both profile configuration paths. Linux engine,
state-restoration/perft suites and Windows scalar/AVX2 builds are required.

Bounded conversion replay settings, hashes, annotated games and outcomes are
recorded under `experiments/evidence/rule50-eval-damping-20261117/`. These ten
fixed endgame starts are diagnostic evidence, with no strength or baseline
acceptance implied. No DTZ, target redesign or large strength match is included.

Implementation validation passed (68 targeted Python checks, engine/state
suites, match-statistics checks, perft, Linux and Windows scalar/AVX2 builds).
The completed [conversion replay](evidence/rule50-eval-damping-20261117/README.md)
converted KBBK 5/5 and KBNK 1/5 both off and on. Damping prolonged three KBBK
lines and changed one KBNK draw to insufficient material; it showed no
conversion improvement on these starts. It remains disabled and unadopted.
