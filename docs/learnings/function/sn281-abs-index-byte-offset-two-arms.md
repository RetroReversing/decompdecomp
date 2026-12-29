---
title: SN GCC 2.8.1 table read by absolute index negates and shifts in the negative arm
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:
A table read by |i| (`bltz; j; sll` / `negu; sll; addu base`) in a static helper, three times in one function. sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32.

The source change, and the measured result before and after (scores, the judge used):
`s16 *t = D; if (i >= 0) o = i * 2; else o = -i * 2; return *(s16 *)((u8 *)t + o);` is exact (0, app judge). Rule `abs_index_branch_offset` (decomp-repair #8277) takes two near-misses (2410, 1895) to 0.

Failed experiments that would otherwise be repeated:
`t[i >= 0 ? i : -i]` (gcc folds `-i` into a subtraction from the base, 1860-2000), `t[i >= 0 ? i : -i]` through an abs helper (1895), `else { o = -i; o *= 2; }` (485), separate returns (3460).

What is controlled evidence and what is one function:
One function, three sites.
