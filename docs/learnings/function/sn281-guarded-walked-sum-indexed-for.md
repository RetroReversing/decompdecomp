---
title: SN GCC 2.8.1 guarded walked-pointer sum swaps counter and cursor registers
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:
Two prefix-sum loops; in the second the counter and cursor registers were swapped. sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64 (the function's range was set to KMC 2.7.2, where the same C scores 3345).

The source change, and the measured result before and after (scores, the judge used):
`if (c && 0 < n) { s32 j = 0; p = base; do { s += *p; p++; j++; } while (j < n); }` -> `if (c) { int j; for (j = 0; j < n; j++) s += (base)[j]; }`: 30 -> 0 (app judge). Rule `guarded_counted_walk_sum_indexed_for` (decomp-repair #8280).

Failed experiments that would otherwise be repeated:
Keeping `0 < n` in the guard with the `for` scores 200; a walked pointer in a `for` scores 60.

What is controlled evidence and what is one function:
One function.
