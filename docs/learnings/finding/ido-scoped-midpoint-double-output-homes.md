---
title: IDO 5.3 assigns paired double output homes within a staged midpoint scope
kind: finding
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
families: [ido_two_double_outputs_scoped_midpoint]
---

A MIPS coordinate adjustment calls a scalar helper to obtain a delta, calls a second scalar
helper for a midpoint, then passes that midpoint to a helper that writes two independent
`f64` outputs. The caller performs two sequential coordinate updates with those outputs
and uses the original delta once more. The initial source kept all three locals in the
function scope and nested the midpoint call in the output helper argument.

All 65 instructions aligned at score 3. The first output already occupied `sp+0x28`, but
the second occupied `sp+0x30` instead of `sp+0x20`. Its address passed in `$a1` and its
two `lwc1` instructions were the only differences.

| Source change | Score |
| --- | ---: |
| Name the midpoint result at function scope | 10 |
| Name only the midpoint input | 21 |
| Scope both outputs and their stores with the named midpoint, keeping the old declaration order | 6 |
| In that scope, declare outputs in the order they are passed | 0 |

The scoped version in the old order used both native slots with their roles reversed.
Swapping the declarations in that scope restored the first output to `sp+0x28` and the
second to `sp+0x20`. The delta stayed in function scope at `sp+0x38`. The changes preserve
both coordinate store positions, the later coordinate reload, and all helper arguments and
floating-point operations. Earlier two-output aggregates and a short output-only scope
had tied score 3.

The repair generates the exact 65-instruction match from the score-3 source. Its guard
checks the helper declarations and stack address roles and refuses outputs used after the
new scope. This isolates the declaration-order effect with the midpoint scope present in
one verified case. [decomp-repair #7768](https://github.com/RetroReversing/decomp-repair/pull/7768)
