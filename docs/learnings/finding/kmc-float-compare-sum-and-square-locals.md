---
title: kmc float compare sum and square locals
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

A 498-instruction object state machine with float squared distances (`mul.s`, `add.s`, `c.le.s`) and a clamped
cube. With `-g` and every instruction right, only float register rows were left (70 by the app's judge).

Three source changes, each lowering the score on top of the last (70 -> 40 -> 15 -> 0):

- `if (x * x + z * z <= K)` written as `sum = x * x + z * z; if (sum <= K)`, one new `f32` local for both tests.
  Reusing the function's cube local also gave 0; a statement expression with a block local gave 30.
- `s = E * 0.5f; h = A - (B - s * s) * C;` written as
  `{ f32 half = E * 0.5f; s = half * half; h = A - (B - s) * C; }`.
- `s = (K1 - v) * K2; t = s * s * s;` then the clamp on `t`: the two locals' roles exchanged.

Each is a JSON rule in decomp-repair: `float_product_sum_compare_local`, `float_square_into_base_local`,
`float_cube_clamp_local_swap`.

Failed: the squares written as one expression in place of the base local (10), a block local for the cube
with the old roles (10). One function only; why the allocator chooses these registers was not traced.
