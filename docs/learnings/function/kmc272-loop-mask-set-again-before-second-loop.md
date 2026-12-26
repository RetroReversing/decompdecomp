---
title: A parameter's mask set again before the second of two search loops, not written in its test (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

87 instructions: one lookup by a `u16` id written out twice, each a loop comparing a call's result with the id. The
target has `andi $s2, $s3, 0xffff; addiu $s1; move $s0` before both loops; at the second ours had the `andi` last.

The source change, and the measured result before and after (scores, the judge used):

The best tested the mask local in the first loop and `arg1 & 0xFFFF` in the second. Setting the local again
(`v = arg1 & 0xFFFF;`) ahead of the second loop's two start values and testing it: 60 -> 0 in the app, with or without
the best's `do { } while (0)` fences, and with a second local too. In the test the mask lands just before the loop,
after the start values. decomp-repair rule `loop_mask_invariant_set_again_before_start`.

Failed experiments that would otherwise be repeated:

- The lookup as a `static inline` helper called twice (three spellings): 450.
- An earlier session's id temporaries and argument orders: 665 to 1684 (its note).

What is controlled evidence and what is one function:

One function. The placement by the loop pass is what the two orders show; its dump was not read.
