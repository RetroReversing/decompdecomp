---
title: narrow accumulator guarded update through word copy
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 58-instruction predicate over a bit table (an N64 game): an `s16` accumulator ORs a byte per set bit of an
`s16` argument in a ten-step loop, then a nested loop tests the accumulator against shifted `s16` masks. Built with
sn-n64-281 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The target sign-extends the accumulator
into another register before the bit test (`sll $v0, $t1, 16; sra $v1, $v0, 16; ..; beqz; or $v1, $v1, $v0;
addu $t1, $v1, $zero`).

The source change, and the measured result before and after (scores, the judge used):

The app's judge. A clean typed rewrite with `if (bit) { mask |= T[i]; }` scored 810: no extension. The update
through a word copy made before the test, `{ s32 w = mask; if (bit) { w |= T[i]; } mask = w; }`, or a
`static __inline__ s16 add(s32 mask, ...)` helper holding the test, scored 0.

Failed experiments that would otherwise be repeated:

The same copy or helper parameter declared `s16`: 380. A ternary assigned to the accumulator: 810. A helper that only
ORs, called under the test: 810. The accumulator itself declared `s32`: 740 and more.

What is controlled evidence and what is one function:

One function. The library's `narrow_local_wide_copy_update` rule offers the word copy.
