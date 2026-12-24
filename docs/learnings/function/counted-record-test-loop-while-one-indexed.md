---
title: a counted test loop with an unrotated top exit is while(1) over a subscripted record table
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 58-instruction N64 function: a callee fills six floats in a stack frame (three min/max pairs), then a loop over
five records of a global table (four floats, three indices; 0x1C bytes) returns 0 at the first record whose weighted
sum exceeds its limit, else 1. The loop keeps its exit test at the top (`slti; beqz`), jumps back with `j`, and steps
a record pointer. Float registers are all even, so the function needed `-mfp32` as its own profile.

The source change, and the measured result before and after (scores, the judge used):

The app's judge (fast_judge, then the app's suggest): m2c's `goto` draft with a stepped record pointer and a temporary
for every field and partial product scored 780; the exact source is
`while (1) { if (i >= 5) return 1; if (T[i].limit < T[i].x * xs[T[i].index0] + T[i].y * -ys[T[i].index1 == 0] +
T[i].z * zs[T[i].index2]) return 0; i++; }` (0). The stepped pointer in the target is the compiler's own reduction of
the subscript.

Failed experiments that would otherwise be repeated:

A `for` loop rotates the test (595). From the draft: `while (1)` alone 1890, the subscript alone 1840, both together
780; the exact source with a `p` pointer instead of `T[i]` 1355; with the sum written `z*c + (x*a + y*b)` 560.

What is controlled evidence and what is one function:

One function. The repair library did not reach it from the draft (all families, 400 of 1078 children judged).
