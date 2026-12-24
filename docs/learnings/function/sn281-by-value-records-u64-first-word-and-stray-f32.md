---
title: A u64 first double and a stray f32 hide two by-value double records
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
families: flat_double_params_struct_by_value, unused_parameter_drop
---

What the function (or case) looked like and the exact compiler and flags:

A 30-instruction leaf in a bowling game: the difference of two records of three `f64`, written to `*out` and returned.
The saved best was `void *f(void *out, u64 a, f64 b, f32 unused, f64 c, f64 d, f64 e, f64 g)` reading the first value
as `*(f64 *)&a`, with the result's members stored second, third, first. The target stores `$a2`/`$a3` with two `sw` to
`0x20($sp)` (the caller's home slot) and loads the six doubles from `0x20` to `0x48` in turn. The function's profile
was `-mfp64`, whose odd float registers the target never uses.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, then the app's `suggest`:
- saved best: 572 under `-mfp64`, 567 under `-mfp32`.
- `Vec3d *f(Vec3d *out, Vec3d lhs, Vec3d rhs)` with a local difference copied out: 30 under `-mfp64`, 0 under `-mfp32`.

From the saved best, one edit at a time under `-mfp32`:
- `u64` retyped to `f64` alone: 1192. Dropping the unused `f32` alone: 573. Both: 1198.
- then `flat_double_params_struct_by_value` (it makes no child of the saved best, where the `f32` ends its run of
  doubles and `u64` is not one): 147.
- then the member stores in field order: 0.

Failed experiments that would otherwise be repeated:

`prove_chain.py` with the regrouping, `independent_statement_swap` and `unused_parameter_drop` from the second state
stopped at 144.

What is controlled evidence and what is one function:

One function. A request on the repair list asks the regrouping module to take all of these as one child.
