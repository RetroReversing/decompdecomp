---
title: Float register swap in a matrix builder decided by store statement order
kind: function
compiler: SN GCC 2.8.1 -O2 -mips3 (N64)
evidence: verified
date: 2026-12-29
---

A float rotation matrix from three sine/cosine pairs (libultra's `guRotateRPY` shape), SN GCC 2.8.1
`-G0 -mips3 -O2 -mfp32`, 193 instructions. At 110 only registers differed: two of the sine/cosine loads had swapped
`$f6`/`$f8`, and every product downstream with them. Both values are local-alloc quantities whose priority is set by
their live lengths in the first scheduler's order.

Moving the `m[2][2]` store to the end of the block (110 -> 75) and the `m[0][1]` store after `m[2][0]` (-> 0) matched
(the app's judge). Store order among distinct members changes no behaviour.

Failed: every order of the three shared products, every order of the last five stores alone, operand order of single
products, temporaries' declaration order. A hill climb over every single statement move and swap of the block
(533 candidates a round, two rounds) found it.

Evidence: one function, verified.
