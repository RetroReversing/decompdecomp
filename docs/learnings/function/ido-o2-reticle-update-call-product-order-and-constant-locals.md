---
title: IDO -O2 - a target reticle update, the second factor's call made first, and two float constants whose locals fill the frame
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul (ido-5.3 gives the same bytes)
evidence: verified
date: 2026-12-25
---

What the function looked like: 337 instructions (`aero-fighters-assaul/func_8030916C`). Two camera matrices, a point placed
by sines and cosines and projected to the screen, four hit tests half a degree either side of the aim, and a size that
shrinks with the hits. Saved best 8760.

Typed C written from the target (a record for the reticle, `f32 [16]` matrices, locals in the order of the frame,
float constants as literals), judged by the app's judge:

- 1000: the first compile, `m[12] + p->dist * fastSin(-p->yaw) * fastSin(p->pitch + K)`.
- 410: the clamped size in a local, `size = ..; if (size < K) { size = K; } p->size = size;`.
- 100: the product as `fastSin(p->pitch + K) * (fastSin(-p->yaw) * p->dist)`. The target calls the pitch's cosine first
  and multiplies by it last (`mov.s $fs0, $fv0; jal; mul.s $ft3, $fv0, $ft2; mul.s $ft0, $ft3, $fs0`), so it is the first
  factor and the rest is in parentheses. A named local for it: 5 at best, with the frame wrong.
- 0: the half-degree step and the clamp's bound in `f32` locals. The instructions don't change; each local takes a frame
  word, and the frame was 8 bytes short. The step with a local for `400.0f - count * 100.0f` instead: 5, the step alone 5.

Failed: `yaw = p->yaw; pitch = p->pitch;` locals for the missing words (6146, literals shared and out of place).

`mfc1 $a3, $fs0` before `lockOnTarget`: the fourth argument is `0.0f` to an `f32` parameter in this file, though the
callee's own C has `s32` there. With `0` it is `move $a3, $zero`, and the float registers after it move (800).

From m2c's untouched draft `prove_chain.py` reaches 0 in five runs without a hand step (9148 -> 1045 -> 1040 -> 244 -> 224 -> 0):
decomp-repair `m2c_call_product_named_factor_written_first`, `ido_clamp_bound_and_step_float_locals`, and wider
`m2c_shared_zero_last_argument_float`, `m2c_float_member_temp_reread`, `field_pointer_local_read_again`. Order matters:
`m2c_float_member_temp_reread` before `float_literal_global` (literals on the draft with its temporaries: 2515 -> 6476),
and `m2c_field_record_view` after both.
