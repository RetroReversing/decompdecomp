---
title: sn281 discarded call result is the handle
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:
An N64 heap report of 221 instructions (south-park-chef-s-l func_80106CB0, sn-n64-281 -G0 -mips3 -O2 -mgas -meb
-mcpu=VR4300 -mhard-float -mfp64). The draft dropped the result of its first call and gave the handle variable the
result of the next one: `f(x, &D); ..; v = g(&E); h(v, v);`. The target has `jal f; ..; jal g; move $s3, $v0` (the
delay slot runs before g, so $s3 is f's result) and `jal h; move $a1, $v0`.

The source change, and the measured result before and after (scores, the judge used):
`v = f(x, &D); ..; h(v, g(&E));`, with f declared `s32` instead of `void`. 65 -> 0 in the app's judge. The one edit
is enough; passing the function's own parameter to f instead of an unset local changes no instruction.

Failed experiments that would otherwise be repeated:
A pointer local for `&E` set at the top of the function moves its `lui` above the first call (worse than 65).

What is controlled evidence and what is one function:
One function. decomp-repair `call_slot_prior_result_register` (#8128) makes the edit from the 65 source.
