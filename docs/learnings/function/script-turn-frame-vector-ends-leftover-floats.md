---
title: Two dead float stores 8 bytes apart are a frame vector, and floats left in registers are not arguments
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function looked like: a 74-instruction N64 script command that turns an actor towards a map point. Two halfwords
are converted (`lh; mtc1; cvt.s.w`) and each is also stored, `swc1 0x10($sp)` and `swc1 0x18($sp)`, and never read back.
The saved best was m2c's draft: a call's result lost (`func(unset_v0)`), two scalars, no frame stores, and an arc
tangent call with four floats, `f(A - y, B - x, x, y)`.

The source change, each step from the draft (the app's judge without a claim): the two leftover arguments and the
prototype's dropped, 1302 -> 1147; `f32 v[3]; v[0] = E; v[2] = F;` for the scalars, 231 (531 alone); the callee's result
passed on to the next call, 0. Written from the matched function beside it, it was exact at the first compile.
decomp-repair rules `m2c_float_difference_operands_trailing_arguments_dropped` and
`converted_pair_kept_in_frame_vector_ends` (#6604), with `call_result_into_next_argument`, now do all three.

What failed: `prove_chain` with every family before those rules stopped at 301, using `(void)&x;` and a `volatile` pad for
the frame stores: with adjacent scalars the homes are 4 apart, and the leftover arguments cost `mfc1 $a2` and `mfc1 $a3`.

One function; the target never writing `$a2` or `$a3` before the `jal` is what tells leftover floats from arguments.
