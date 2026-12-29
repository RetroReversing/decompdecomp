---
title: a shared sum minus a chosen literal is computed once, then stepped and shifted per arm
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 1,307-instruction N64 texture strip drawer. The bottom edge of each texture rectangle is one lower in copy mode. The
target computes the sum once, then tests: `li 4; bnel; sll v0,v1,2` with `addiu v0,v1,-1; sll` in the other arm, so
the shift is in both arms but the sum is in neither.

The source change, and the measured result before and after (scores, the judge used):

Write the sum once and subtract the choice: `(y + (s32)(rows * scaleY) - (step == 4 ? 1 : 0)) << 2`. The judge is
fast_judge. With only this undone in four rectangles (`step == 4 ? (sum - 1) << 2 : (sum) << 2`): 8670 -> 0. fold
distributes the subtraction and the shift over the conditional by itself, and keeps the sum in a SAVE_EXPR (inferred
from the output, not traced in the compiler).
decomp-repair's rule `ternary_shared_sum_choice_as_term` makes the edit.

Failed experiments that would otherwise be repeated:

Scored on an earlier version of the function, so only their order counts: the sum in a local (16746), an inline
function (6450), the ternary with the sum in both arms (11513).

What is controlled evidence and what is one function:

Controlled on this function (one edit undone, the rule restores it). A 1,391-instruction drawer of the same game
written with the same term from the start matched on its first compile.
