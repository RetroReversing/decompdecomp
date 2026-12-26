---
title: p - 0x80000000 subtracted from a size stays whole only as a named local (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 49-instruction N64 heap function that sets
up its first block and returns the largest free one, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`. The target computes
`p - 0x80000000` first and subtracts that from the memory size; the saved best (690) subtracted 0x80000000 from the size
and then `p`, with every register of the function one place off.

The source change, and the measured result before and after (scores, the judge used), all in the app's judge:

- the first block's pointer a local of its own, not the list walk's: 690 -> 410 (`arm_private_rename`);
- the address a named local, `a = (s32) q - 0x80000000; q->size = (size - a + 7) & ~7;`: 690 -> 155 alone, 0 with the
  first. A `static inline` that returns the address is exact too. decomp-repair's `pure_temp_inline` gives an exact
  child from 410, so `prove_chain.py --families all` goes 690 -> 410 -> 0.

Failed experiments that would otherwise be repeated: with the address written inside the expression, `(s32) q`, `(u32) q`
and `(u32) ((char *) q - 0x80000000)` all stay at 410 with an `s32` size, whatever the order of the global's store
and the loop's form.

What is controlled evidence and what is one function: one function. The compiler regroups `x - (p - C)` when it is one
expression; a separate statement keeps the grouping.
