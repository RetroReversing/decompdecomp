---
title: GCC 3.0 (GBA) constants set after a call in saved registers were written before it
kind: finding
compiler: gcc-3.0-gba -Os -mthumb
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

`gcc-3.0-gba -Os -mthumb -mthumb-interwork -mcpu=arm7tdmi`, 56 instructions: an allocator call, then a loop that
fills the returned table from four counters. The target sets the counters' constants after the `bl`, yet keeps them
in r4-r7, while the returned pointer stays in r0 through the loop.

The source change, and the measured result before and after (scores, the judge used):

Writing the constant initialisers before the call (the loop's start value among them, `for (; i != N; i++)`): the
standalone judge 1260 -> 0. The second scheduler moves the constants past the call, so their place in the listing
does not show where the source set them, but the registers do: a value live across a call takes a saved one.
decomp-repair rule `thumb_constant_inits_before_the_call`.

Failed experiments that would otherwise be repeated:

Reordering the assignments after the call (1065-1250); `prove_chain --families all` (1065 -> 670).

What is controlled evidence and what is one function:

One function. Under -O2 the same source scores 3425.
