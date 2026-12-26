---
title: An entry test's masked value sits in the local the function sets next
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 197-instruction N64 camera update, a matched function's twin but for its first statement, `if ((u32) ((p->a - p->b) & 0xFFF) < 0x400U) { p->a =
p->b; }`. The target keeps the masked value in its own register (`andi $v1, $v0, 0xfff; sltiu $v0, $v1, 0x400`), and the parameters'
copies come first in the prologue. The value was stored in the distance local that the function sets again further down: 480 -> 0 (the
app's judge). A new local for it changes nothing (480), as `u32` or `s32`; a second, never-true test 725.

The saved best (355) had a copy of the first parameter instead, a dead end. Controlled: decomp-repair `entry_mask_test_in_later_local`
(#6601) makes 480 -> 0, and from the best 355 -> 345, after which older library steps reach 0 (120, then 0).
