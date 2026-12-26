---
title: An outer test's distance local also takes the distance inside the loop (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

Two N64 functions (122 and 131 instructions) test a sphere against a model's bound, then walk its faces: the distance to each face's plane, then to its
centre. Both stood at 5 with one row, the operands of an addition:

    target  lwc1 $f0, 0xC($v0); add.s $f0, $f1, $f0; abs.s $f0, $f0      ours  add.s $f0, $f0, $f1

The bests wrote `__builtin_fabsf(p->d + (a + b + c))`. The match is `dist = a + b + c + p->d; if (__builtin_fabsf(dist) < radius)`, with
`dist` the local that held the outer distance (`dist = dx * dx + dy * dy + dz * dz; if (dist < rr + k)`): 5 -> 0 in one edit, in both.

Why: local-alloc ties a sum's result to its first operand when both live in one block, so `sum + p->d` alone goes to the sum's register (40, eight
rows). A local set in two blocks is not local-alloc's: global.c colours it, nothing is tied, and it lands in the loaded member's register with the sum
still the first operand. The outer sum shows the same thing (`add.s $f0, $f1, $f0; c.lt.s $f0, $f3`), while the third distance, which has no shared
local, is tied (`add.s $f1, $f1, $f0`). That pattern says which sums share the local.

The second lever, for a source without fences: the radius used in the loop is a copy made inside the `if` (`f32 rad = radius;`), 75 -> 0. The two
halves of its life then rank separately, and the radius is coloured before x, y and z. The saved best had `do { } while (0)` round two statements for it.

Failed: `sum + p->d` inline 40; a fresh local for it 40; the squared face radius's local shared with it 50; copies of x, y, z as well as the radius 265;
an inline helper for the loop (the shared local cannot be named in it: 5 at best).

Verified by the app's judge on both functions; a typed rewrite of the second was exact at its first compile. decomp-repair rule
`fabs_sum_into_outer_compared_local` makes the first edit.
