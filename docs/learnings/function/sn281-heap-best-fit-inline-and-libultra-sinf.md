---
title: sn281 heap best fit inline and libultra sinf
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2; gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

An N64 heap with 21 size bins: a 77-instruction best-fit search (stuck at 1055) and a 103-instruction
allocator (stuck at 1155) that contains the same search inlined (sn-n64-281 -G0 -mips3 -O2). In the same game, a
104-instruction double-polynomial sine (stuck at 745 under KMC -O2, 1140 under its own -O1 profile).

The source change, and the measured result before and after (scores, the judge used):

- Search, typed rewrite (records, indexed `for` over the bins): 465. The inline bin-index helper shifting its own
  parameter (`size >>= 1;` in place of `s32 n = size >> 1;`): 260 alone. `data = (u32) block + 0x20;
  data = (data + mask) & ~mask;` in place of one expression: 205 alone (decomp-repair `offset_then_mask_align`).
  Both: 0.
- Allocator: the matched search as a `static inline` taking `&block` and `&data`, then the call: 0 at the first compile.
- Sine: it is libultra's `gu/sinf.c`. The published body (`ix = *(int *) &x; xpt = ix >> 22; xpt &= 0x1ff;`, the
  `ROUND` macro, polynomial and pi halves as ROM doubles) under `-O2 -mfp32`: 0 at the first compile.

Failed experiments that would otherwise be repeated:

Patching the m2c drafts (goto loops, walking pointers, literal-address casts) stayed at 1055 and above.

What is controlled evidence and what is one function:

The two single-edit scores are controlled measurements on one function. The rest is one function each.
