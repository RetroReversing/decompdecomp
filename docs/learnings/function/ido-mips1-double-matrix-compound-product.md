---
title: IDO MIPS I matrix accumulation takes the row factor first
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: controlled
date: 2026-12-27
families: member_self_update_compound
---

A 97-instruction N64 routine computes a double-precision 4×4 matrix product into a stack matrix and copies it to two destinations. For each element, the target stores the initial product and each of the three partial sums. Each addition takes the reloaded accumulator as its first operand. The stack layout and paired MIPS I loads and stores already matched.

The inherited source scored 1368 under the active profile. The retained alternate scored 55 under the flags above, with eleven differing floating-point register rows. Each partial sum used an explicit assignment with the strided column read first in the product. Writing it as `cell += row[i][k] * column[j + stride];` preserved the term and store order. Changing the first accumulation alone scored 30. Changing the first two scored 5, and applying it to all three scored 0. The app independently verified and saved the match.

Changing only the assignment form at all three sites scored 120. Changing the second accumulation alone, including its factor order, scored 45. The third alone tied 55. Named matrix fields and typed destinations also tied 55. A bounded installed-family proof made no improvement. These measurements are from this one function.
