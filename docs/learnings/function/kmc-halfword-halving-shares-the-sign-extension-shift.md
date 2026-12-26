---
title: A halfword halved with `/ 2` takes its sign bit from the sign extension's own shift
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An 83-instruction N64 function that sets an object moving to a point in a number of frames. The target enters with
`sll $a2, $a2, 16; sra $a3, $a2, 16` and halves with `srl $v0, $a2, 31; addu $v0, $a3, $v0; sra $v0, $v0, 1`: the sign
bit comes from the shifted word that is still there. The saved best (125) wrote the rounding out,
`(arg2 + ((u32) (arg2 << 0x10) >> 0x1F)) >> 1`, which shifts a second time, and had an `f32 unused_parameter` that put
the count in `$a3`.

Source change (the app's judge): `arg2 / 2` alone 35, the float parameter dropped alone 140 (worse), both 0. Judge the
two together: the parameter looks right while the rounding is written out.

Failed before: the count sign-extended once into an `s32` local, 125 with the same extra `sll`.

Controlled: from the saved best decomp-repair `halfword_sign_bias_halving` then `unused_parameter_drop` give 0. One
function.
