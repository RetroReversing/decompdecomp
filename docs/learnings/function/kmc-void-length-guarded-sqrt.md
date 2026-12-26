---
title: A void draft that ends in a guarded, unused square root returns the length (KMC GCC 2.7.2, 977 -> 0)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 26-instruction vector length nobody calls directly. m2c drafted it `void`: `if (d != 0.0f) { v = sqrtf(d); if (v != v) { f(d); } }`,
with no use of `v`.

The `sqrt.s; c.eq.s; bc1t; jal` is GCC's own expansion of `sqrtf`, and the result stays in `$f0`, where the test's zero already is, so the
target shows no return. `f32` return type with `if (d != 0.0f) { return sqrtf(d); } return 0.0f;`: 977 -> 0 (the app's judge).
`if (d == 0.0f) { return 0.0f; } return sqrtf(d);` is exact too.

Failed: `if (d == 0.0f) { return d; }` needs a `mov.s $f0, $f12` (310).

One function. Library: decomp-repair rule `sqrtf_magnitude_guard_returned` (#6567), which makes the exact source from the draft in one child.
