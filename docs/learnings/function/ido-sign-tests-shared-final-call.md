---
title: Positive and negative status arms converge on a shared final call under IDO 5.3
kind: function
compiler: ido-5.3 -O2 -mips1
evidence: controlled
date: 2026-12-26
families: [early_return_tail_else]
---

A 48-instruction N64 state handler read a signed status, performed separate updates for positive and negative values, then ran a common update function. The donor-derived candidate used a void return at the end of the positive arm and an independent negative test immediately after it. The target's unconditional branch from the positive arm lands on the final `jal`. The `bgez` after the first arm jumps to the same label. In the candidate, the positive arm jumps past the call to the epilogue.

All measurements used `ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

| Source change | Linked score |
|---|---:|
| Saved source with the early return | 10 |
| Remove the return and make the negative test an `else if` | 0 |
| Replace the return with a goto to the shared call | 0 |
| Remove the return and keep the two independent tests | 600 |
| Repeat the final call in the positive arm and keep the return | 480 |

The app recorded the `else if` candidate as byte-identical under the existing profile. Inspect the branch destination when every other instruction agrees. In this case it determines whether the positive status runs the shared call. The repair uses the common target label and the final call as assembly guards. [decomp-repair #7464](https://github.com/RetroReversing/decomp-repair/pull/7464)
