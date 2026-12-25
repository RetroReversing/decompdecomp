---
title: IDO 5.3 -O2, an entity table pass whose id and position are read again beside their locals, and a byte tested with an exclusive or (15972 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

## Case

A 242-instruction N64 pass (`aero-fighters-assaul` `func_8021BE28`, since named `drawVisibleCameraEntities`) over a table of 0x24-byte entities:
skip the unused and hidden ones, look the model up, measure the distance to the camera, pick a level of detail, draw the model or queue it.
The project's profile is ido-7.1; the saved best stood at 4238. The loop has the split bound of ido53-billboard-pass-split-loop-bound.

## The signs

- `lhu $v1; bne $v1, $at; or $s0, $v1, $zero`, then `sll $t4, $v1, 2` for the index and `$s0` for two calls: a word local set from the member, and
  the member written again in the index.
- `lwc1 $fv0, 0x30($v0); sub.s $fs1, $fv0, ..; mov.s $fs4, $fv0`: a float local for the later calls, the member read again in the difference.
- `lbu $t6, 0xC7($sp); beql $t6, $s6`, and the next temporary is `$t8`, not `$t7`: an exclusive or.
- `swc1` for some float arguments and `cvt.d.s; sdc1` for the last two: a variadic callee with named float parameters.

## Source changes and scores (isolated judge; the app recorded 0)

A typed source written from the target and the matched siblings' records:

| Source | ido-5.3 |
| --- | --- |
| first compile, the id read from the record everywhere | 1463 (7.1: 1647, 7.1 C++: 7594) |
| `s32 id = ent->modelId;` used everywhere | 740 |
| `x = m[3][0]; dx = m[3][0] - camX;` | 655 |
| `if (modelPass ^ pass)` for `if (modelPass != pass)` | 540 |
| `models[ent->modelId]`, the id's local kept for the test and the calls | 55 |
| `y` as `x`: `dy = m[3][1] - camY` | 0 |

The exact source is 185 under ido-7.1 and 6687 under ido-7.1-ncc.

## From the draft with rules

15972 (m2c) -> 11046 `m2c_split_bound_offset_loop_for` -> 5748 `m2c_split_bound_empty_arms_continue`* -> 3205
`m2c_float_arguments_variadic_callee_prototype`* -> 2115 `m2c_byte_result_two_names_word_local`* -> 1602 `m2c_format_call_stale_registers_dropped`* ->
1217 `m2c_tested_halfword_id_word_local_reread`* -> 847 `m2c_chosen_literal_argument_ternary`* -> 657 `field_pointer_local_read_again` -> 525
`m2c_float_fields_named_and_read_again`* -> 410 `m2c_unknown_return_callees_void` -> 140 `field_pointer_local_read_again` -> 80
`ido_byte_slot_word_parameter_test_xor`* -> 10 `m2c_pointer_table_sum_subscript` -> 2 `ido_sp_declaration_order` -> 0
`m2c_float_member_bound_sum_read_again`* with `ido_sp_declaration_order` (* new or widened in decomp-repair #5794).

## Failed experiments

- The comparison as `pass != modelPass`, `!(modelPass == pass)` or `(s32) modelPass != pass`: the same code, 115 on the finished source.
  `(u32) modelPass != pass`: 110. `(modelPass != pass) != 0`: 5. `modelPass - pass`: 0, as the exclusive or.
- The id's local as `u16`: 1067 where `s32` gives 55. The id set after its 0xFFFF test: 995 where setting it before gives 740.
- One position member read again but not the other: 72 and 73 on the finished draft, 162 with neither.
- `continue` in the arms of the billboard pass's draft: 160 -> 115 at once, but its other steps then stop at 65 instead of 0.

## Scope

One function; every score is measured. Which spelling the source had for the byte test is not known: two give the same bytes.
