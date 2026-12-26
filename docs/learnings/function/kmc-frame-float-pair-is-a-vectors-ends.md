---
title: Two frame floats 8 bytes apart are the ends of a three-float vector
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 76-instruction N64 script command that turns an actor towards a point given by two of its operands. The saved best
(122) held the two converted operands as `volatile f32 sp18; volatile f32 sp10;` with a `volatile s32` pad, and passed a
later parameter to a call the target gives `$v0` (`jal f; ..; move $a0, $v0`).

Source change (the app's judge): `f32 sp10[3];` with `sp10[0]` and `sp10[2]`, the pad gone (`swc1 $f0, 0x10($sp)`,
`swc1 $f0, 0x18($sp)`, the middle element never set), 122 -> 5; the discarded call written as the next call's argument,
117 alone; both 0. The matched neighbours have the same shape (`f32 sp10[3]` filled from the same calls).

Failed before: `volatile` scalars get homes 4 apart and keep each load where it is written; a two-element array (8, then
3 with the argument) has the wrong slots; one local for both looked-up pointers 1047.

Controlled: from the saved best decomp-repair `frame_float_pair_vector_ends` then `call_result_into_next_argument` give 0.
One function.
