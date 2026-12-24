---
title: float constant product copy guard
kind: experiment
compiler: sn-n64-281
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A set-up routine of about 300 instructions, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`. The target
loads 0.5f and 2048.0f as two literals, copies the first register (`mov.s`) and multiplies (`mul.s`), then converts the
product to `u32`. The 2^31 literal of that conversion is loaded right after the 0.5f literal.

The source change, and the measured result before and after (scores, the judge used):

cse folded every direct spelling of the product (a local, an inline helper, `do {} while (0)`, `static const`).
An identical-arm guard, `if (p == NULL) { t = G; } else { t = G; } t *= 2048.0f;`, kept the copy and both literals
(standalone judge, 3090 to 2735). The function was not matched; it stopped at 415.

Failed experiments that would otherwise be repeated:

The guard's label splits the basic block, so sched1 does not hoist the 2^31 literal above the earlier stores.
Holding 2048.0f in a variable set before an earlier block-copy loop, with no guard, places that literal correctly,
but combine merges the copy into the multiply (1435). One-armed guards, other conditions, converted `u32`
assignments for the neighbouring scale fields, gcc 2.7.2 builds, `-O1` and random statement orders did not give both.

What is controlled evidence and what is one function:

All of this is one function. The folding behaviour was checked by repeated compiles of it, not by a reduced test.

Later: the function matched with the neighbouring literal stores written as conversions too
(docs/learnings/finding/folded-unsigned-conversion-splits-later-product.md).
