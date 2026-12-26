---
title: a helper's argument loaded where the helper tests it was not passed by value
kind: finding
compiler: SN GCC 2.7.2 (sn-n64-272-0006) -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A ball flight step, 391 instructions, works out an x position three times: `c * 16 + table[mode] (+ 8 on odd rows) - (w / 17 * 72 +
0x40)`. As a `static inline` helper given the row by value, the row byte is loaded before the helper's own read of the phase;
the target loads it after, at the `xor`.

The source change, and the measured result before and after (scores, the judge used):

From the saved best 880: the offset `u32` instead of `u16`, 180; the constant's sum first, `(v + 8) + x`, 150 (rule
`inline_helper_unsigned_offset_and_constant_first`, decomp-repair #6231). Then the helper as a macro with an `s16` result local, or
with the row's address passed and `*r` read in the test: 0. The last step is on the repair list (1798243694-4ade).

Failed experiments that would otherwise be repeated:

Every type for the row parameter, the operands of the `xor` turned round, the test in a local at any place, both parameter orders and
all orders of the helper's statements: 150 or worse. The macro assigning straight to its destination in each arm: 2260.

What is controlled evidence and what is one function:

One function with three calls, all exact with the same body.
