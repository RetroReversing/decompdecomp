---
title: A float local reused for a negated value that combine folds away is placed by global-alloc
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64 -ffast-math
evidence: verified
date: 2026-12-26
---

A drawbridge update of 332 instructions (`cos`/`sin` calls, two `sqrt.d` heights, `sub.s`, `mul.s`), stuck at 75 with only
`$f20` and `$f21` exchanged between a distance `d` and an angle `ang`. Both were block-local, so local-alloc served `d`
first (8 references over 16 instructions, against about 9 over 48). The target gives `ang` its register first.

The source change: `y = B - (f32) sqrt(P - c * c);` in a later block became `d = -(f32) sqrt(P - c * c); y = B + d;`, with
the first half staged as `d = K; d -= c; .. sqrt(N - (d *= d))`. flow counts `d` in two basic blocks, so local-alloc
leaves it to global-alloc, which runs after it. combine then merges the negation and the add into the one `sub.s` the
target has: no `neg.s` is left and `d` holds nothing there. `B + -E` equals `B - E` exactly in IEEE arithmetic, so the C
computes what the target computes. The spelling is a way to steer the allocator, not evidence of the original source.

Measured with the exact judge: 75 for the plain form, 75 with the first half alone, 0 with both; the app recorded the match.

Failed: `f64` locals, inline helpers, `do { } while (0)` fences, other sum orders, and 1,080 ways of sharing locals between
the eight values (best 20). Reusing `d` for the second distance itself gave 10: it is then global, but the second
distance lands in `$f21` where the target has `$f22`.

One function; the allocator reading comes from the compiler's own dumps. The library rule is
`circle_height_negated_root_shared_local`.
