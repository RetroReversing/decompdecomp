---
title: KMC GCC 2.7.2 -O2: a position and view update whose globals are three-float records, from m2c's draft to 0 by rules
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 533-instruction N64 function, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2` (its own profile, no change). From two stick bytes
and a frame count it steps a roll and a pitch angle, moves an offset through two rotations, pulls it back towards its start and
picks an animation from the pitch. The saved best was m2c's draft (12377). Judged with the app's judge (`fast_judge`); the last
source was confirmed by the app's `compile_and_diff`: matched.

Written once from the target with records and typed prototypes: 1403 at the first compile. Then:

- the two frame floats passed to the rotation (`0x10($sp)`, `0x18($sp)`) as the x and z of one record: 220. As two scalars they sit
  4 bytes apart, and `0.0f` is held in a saved float register where the target stores `sw $zero`;
- the state bit's test in a `u8` local with `pad = 0;` between it and the `if`: 0. With `pad = 0;` first, its `move` takes the first
  branch's slot. `if (test(0x80)) { .. } else { pad = 0; }` is 0 too.

What each part of the shape does (the finished source without it, in the draft's spelling):

| edit undone | score |
|---|---|
| two neighbouring groups of globals as three-float records, now `f32` scalars | 6045 (4030 and 2015 apart) |
| the pitch as a local that starts from its global and is stepped in each arm, now a read of the global in each arm | 3657 |
| `if (G < K) { G = K; }` in both arms, now m2c's condition flag and `goto` | 3545 |
| the `u8` inline predicate | 1200 |
| the roll written the same way as the pitch, its sum once after the arms and the step taken before the global's store | 1297 |
| the frame pair as a record | 1183 |
| the sums stepped in the globals, now m2c's temporaries | 895 |
| `s8 t = x / 16;`, now `(u32) (s32) (x) / 0x10` | 625 |
| two `s16` globals 4 bytes apart as record members | 240 |

A member of a record shows in the target as an address formed in a register and used at offset 0 (`lui $s0; addiu $s0, $s0, %lo(G);
lwc1 $fv1, 0x0($s0)`), here for the first member of one record and the second of the other; a plain `f32` global gets a `lui $at` at each
use. Its neighbours in the same record can still have the plain form. Which member gets the register was not read in `cse.c`.

These made no difference (0 either way): one call after the arms or one in each, `&&` or `&` between the two last compares, which
of two unrelated stores comes first.

Library: decomp-repair #7243 adds `m2c_unsigned_quotient_signed_narrow_local` (the draft's quotient is another program for
negative values), `m2c_decay_or_step_arms_local_start`, `old_global_value_difference_before_call` and `float_globals_vector_ends`. From
the draft those four and the older `leading_float_call_arg_drop`, `branch_orientation`, `typed_draft`,
`m2c_byte_flags_u8_inline_predicate_result`, `tentative_global_pair_direct`, `frame_float_vectors`, `callee_arity_trim`,
`readback_store_barrier`, `masked_read_local_narrow`, `member_alias_pair` and `float_arm_merge` reach 0. A greedy chain takes
`callee_arity_trim` before `leading_float_call_arg_drop`, drops the wrong one of a call's five arguments (the last, not m2c's
stale leading `f64`) and stops at 296; asked for on the repair list.

Controlled: every edit undone alone (the table), each rule run on the draft, on the source without its edit and on the finished
source (no child). One function.
