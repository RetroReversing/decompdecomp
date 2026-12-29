---
title: a rectangle edge at x - 1 - border is x plus a shared offset
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 602-instruction N64 function drawing four viewport borders as fill rectangles from two bases. The target computes
`-1 - border` once (`addiu -1; subu`) and adds each base to it; `x - 1 - border` steps the base first.

The source change, and the measured result before and after (scores, the judge used):

`x + (-1 - border)` for both bases. fast_judge: 3690 -> 0 with only these two edges undone. decomp-repair's rule
`literal_then_local_subtracted_as_one_offset`.

Failed experiments that would otherwise be repeated:

None for this step alone. In the same function a global read again in each iteration had to be a member of a record,
not a scalar.

What is controlled evidence and what is one function:

Controlled on one function.
