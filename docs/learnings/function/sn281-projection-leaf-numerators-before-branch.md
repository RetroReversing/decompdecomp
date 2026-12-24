---
title: A guarded projection leaf computes every numerator before the branch and divides inside the arm
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp32
evidence: verified
date: 2026-12-24
---

An 85-instruction float leaf: a point through a 4x4 `f32` matrix, `if (w != 0.0f)` divide and scale, else store a
constant through three pointers. The single-precision values use even FP registers only (`sdc1 $f20..$f26`), so the
function builds under `-mfp32` where the project's default is `-mfp64` (per function).

The source that matches: all four sums in locals before the `if` (every `lwc1`/`mul.s` sits above `c.eq.s` in the
target), only the `div.s` inside the arm, and the pool word read with `lui $at` written as the literal `10.0f` with
three separate stores in the arm.

Measured with the app's judge. From m2c's draft, which inlines three of the sums in the arm: 8315; sums hoisted 595;
literal too 0. From an earlier attempt under `-mfp32` (435): literal for the extern float 60, the chained store
`t = 10.0f; a = b = 10.0f; c = t;` as three stores 50, the one-pass `do { } while (0)` removed 20, operands of one
`add.s` swapped 0.

The library reaches the last four steps with `float_literal_global`, `carried_constant_chain_split`,
`one_shot_unwrap` and `commute_factor`. Hoisting the draft's sums has no family yet.
