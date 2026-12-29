---
title: A text drawer whose glyph loops keep a sign extension because an earlier product spends the loop-motion budget
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

An 832-instruction N64 text drawer: two loops over the glyphs, each with two products of a glyph's size and a scale.
The target hoists the sign extension of one scale out of the loop, not the other's, and spills that scale.

The source change, and the measured result before and after (scores, the judge used):

loop.c moves an invariant only while `threshold * savings * lifetime >= insn_count`, and each move lowers `threshold`
by 3, so the first product in the body is served first. `top = g->h * sy;` before `w = g->w * sx;` leaves the `sx`
extension in the loop. fast_judge: the other order in both loops 3400, in the second loop only 3445, this order 0.

Also needed, each measured by undoing it alone: a pointer rounded up as `pal = pal + (8 - misalign);` (as
`pal += 8; pal -= misalign;` 120; as `(pal + 8) - misalign` 165; decomp-repair's rule
`pointer_up_literal_down_local_one_offset`), and two display-list commands whose macro computes word 0 into a local
inside `do { } while (0)` (860 without).

Failed experiments that would otherwise be repeated:

For the two commands, the same local in plain braces instead of `do { } while (0)`: 860, no change. The loop notes, not
the local, keep the scheduler from moving across them.

What is controlled evidence and what is one function:

The function is matched exactly; the numbers are this function's only.
