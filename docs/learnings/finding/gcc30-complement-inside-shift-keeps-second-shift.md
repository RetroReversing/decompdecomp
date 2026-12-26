---
title: GCC 3.0 merges equal shifts across blocks, and a complement inside one of them keeps it apart
kind: finding
compiler: GCC 3.0 (gcc-3.0-gba) -Os -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 210-instruction Thumb function that tests bit 1 of
a length, `lsrs r3, r6, #1; bics r5, r3; cmp r5, #0`, and a few instructions later shifts the same length again, `lsrs r0, r6, #1`.

The rule: gcse and cse2 keep one `x >> 1` for the whole function, so `1 & ~(x >> 1)` beside a later `x >> 1` shares its
shift. In `(~x >> 1) & 1` the shift's operand is the complement, another value for both passes. Only combine, which runs later, moves
the `not` out of the shift, and it still writes `lsrs; bics`. Two equal shifts in the target where one would do say that the C
of one of them was not the same expression.

The source change, and the measured result before and after (the isolated judge; the app recorded 0):

| the flag | score |
| --- | --- |
| `1 & ~((s32)len >> 1)` | 200: two shifts, but `asrs` |
| `1 & ~(len >> 1)`, `!((len >> 1) & 1)`, `(len & 2) == 0`, `1 - ((len >> 1) & 1)` | 280: one shift |
| `(~len & 2) >> 1` | 575 |
| `(~len >> 1) & 1` | 0 |

In the same function a call's result stored as the last of a cursor's stores, `*p++ = K; *p = f(..);`, had to be
`*p++ = f(..);` (480 -> 200): the post-increment copies the old cursor before the call, so the copy and not the cursor lives across it
(`strh r3, [r2]; adds r4, r2, #2; bl f; strh r0, [r4]`).

What is controlled evidence and what is one function: a homemade pair compiled with the pinned `cc1`,
`f = (~x >> 3) & 1; if (f) put(9); return x >> 3;` against `f = ~(x >> 3) & 1; ...`, has two shifts in the first and one in the
second. The operands were read in the `.gcse` and `.combine` dumps of the function. The post-increment is one function, read in
its `.rtl` dump. decomp-repair #7399 has both: `thumb_complement_before_shift_bit_test`, `thumb_last_call_store_through_postinc`.
