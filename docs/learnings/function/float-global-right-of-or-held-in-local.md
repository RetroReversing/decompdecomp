---
title: float global right of or held in local
kind: function
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 1029-instruction menu input handler (KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2 -g`) testing two analog inputs
against double literals: `if (x <= -0.3 || y_global <= -0.3)`, with `x` an `f32` local. The target keeps separate
`c.le.d; bc1t; nop; cvt.d.s; c.le.d; bc1f` branches.

The source change, and the measured result before and after (scores, the judge used):

`right = D_global[0]; if (x <= -0.3 || right <= -0.3)` with `f32 right`: 300 -> 0 (the app's judge). Repair:
`float_global_or_operand_local`. Only the first test needed it; the `else if (0.3 <= x || 0.3 <= D_global[0])` did not.

Failed experiments that would otherwise be repeated:

The global read directly in the condition: 300 (the conversion filled the first branch's delay slot). Assigning inside
the condition (`|| (right = D[0]) <= -0.3`): 1165. Both operands as `f64` locals: the compare pair was folded into a
materialised `or` of two booleans.

What is controlled evidence and what is one function:

One function.
