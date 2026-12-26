---
title: A sphere test whose sum of squares lives in the distance local a later loop sets again
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-26
---

A 245-instruction light loop with one difference left, the last `add.s` of `rad * rad <= dx*dx + dy*dy + dz*dz` before
`c.le.s`: the target adds into the x square's register (`add.s $f3, $f3, $f2; add.s $f3, $f3, $f0`), ours into the z
square's. `(zz) + (xx + yy)` kept the x and y registers but tied the sum to z (10); `(xx + yy) + zz` tied it right but
exchanged x and y (65). Every spelling of the test alone stayed at 10 or worse (340 combinations of the order and of
inline helpers for the square, the sum and the length).

The source keeps the sum in the `dist` local that the inner loop sets again:
`dist = ((d.x * d.x) + (d.y * d.y)) + (d.z * d.z); rad = lightRadius + grp->radius; rad = rad * rad; if (rad <= dist)`.
`dist` is set in two blocks, so global.c allocates it, after local-alloc placed the squares. 10 -> 0 in the app's judge.

Both halves are needed: `dist` with `(rad * rad) <= dist` had been judged 270 to 1085 by earlier agents and was given
up; `rad = rad * rad` with a local of its own for the sum is still 10 or 65; with z first in `dist` it is 5.
decomp-repair rule `sphere_test_sum_in_reused_local`.
