---
title: A comparison with a conditional loads its other side before the conditional only when that side is not a plain variable (GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

`fold` (fold-const.c) moves a comparison into the arms of a conditional: `(v < 0 ? -v : v) > R` becomes two comparisons, one an arm. When R
is not a constant and not a plain variable (a record's member, a load through a pointer), it is saved and evaluated first; a scalar global is
simply repeated in each arm.

So in the target `sub.s; c.lt.s; lui $at, %hi(R); lwc1 $ft0, %lo(R)($at); bc1f; neg.s; c.lt.s` (R loaded once, ahead of the sign's branch) means R
is a member of a record, or sits behind a pointer. With `extern f32 R;` the load appears in each arm, after the `bc1f`. Turning the
comparison round (`R < ABS(v)`) changes nothing.

Evidence: a camera kept at a distance from its subject, two axes, 267 instructions, `#define ABS(v) (((v) < 0.0f) ? -(v) : (v))`: R a scalar 2470, a
one-member record or the real record's member 110, and 0 once the two edges are locals of each axis's block, shared by its two arms (one pair for the
whole function 90, a pair an arm 110). An inline `f32 absf(f32)` is another program: 3910 and up.

m2c drafts this as `if (t < 0.0f) { if (R < -t) { goto L1; } goto L2; } if (R < t) { L1: ..`. decomp-repair's rule `threaded_absolute_distance_snap`
(#6756) writes the conditionals back (2360 -> 0 in one step).
