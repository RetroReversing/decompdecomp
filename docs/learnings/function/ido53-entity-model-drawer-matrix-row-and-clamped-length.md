---
title: IDO 5.3 -O2: a matrix table's row passed as an array loads its base first, and a length clamped by a macro calls twice (m2c's draft to 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 237-instruction N64 entity model drawer (`aero-fighters-assaul` `func_8021C9C0`, since named `drawEntityModel`), recorded under
`ido-7.1`: it calls the entity's hook, notes the entity's index in a list, puts a 2x2 rotation into the entity's float matrix, walks a
table of 0x24-byte nodes with a matrix push a node, pops, and puts the four floats back. The same node walk as
ido53-node-walk-stepped-offset-fixed-point-halves. m2c's draft passes a stale float to the hook, scales a `u16` index twice and
has the walk as gotos. It compiles after the app's own compile-error repair (one `*(s32 *)` on a word global's sum).

The source change, and the measured result before and after (`fast_judge` under ido-5.3, then the app's own trial, exact):

Written by hand from the siblings' record types and loop forms: 164 at the first compile, 155 with the clamped length declared last
(stack rows), 0 with the matrix argument `gMatrices[ids[i]].m`. The same source scored 1539 under ido-7.1.

From the draft the library alone gets to 0, with picked families (see the last failed experiment) (* = new or widened in decomp-repair #5748):

| Step | Score |
|---|---|
| m2c's draft, made to compile | 10177 |
| m2c_float_parameter_pair_quotients_in_place *: `arg3 /= len; arg4 /= len;` | 6680 |
| m2c_ido_record_walk_goto_break_continue_for | 4380 |
| m2c_element_address_temp_fields_subscripted | 3410 |
| m2c_field_pointer_scaled_index_subscript *: `ids[i]`, not `ids + i * 2` | 2516 |
| m2c_masked_byte_parameters_u8 | 1713 |
| m2c_callback_leading_stale_float_argument_drop * | 1399 |
| m2c_clamped_call_result_ternary * | 1111 |
| guarded_do_mid_step_for | 846 |
| m2c_flag_comma_preset_if_else | 756 |
| m2c_scaled_call_argument_record_subscript | 651 |
| parallel_block_local_merge | 193 |
| matrix_base_shift_row_argument (widened *) | 34 |
| m2c_record_pointer_frame_copy_one_name | 32 |
| callback_table_local_inlined (widened *) with m2c_suffixed_webs_one_local | 18 |
| ido_spill_home_order | 0 |

What each spelling is worth, one edit undone at a time from an exact source:

- **The matrix argument.** `T[i].m` or `((f32 (*)[16]) T)[i]`, an array that decays, gives `addu $a0, base, index`. `&T[i]`, `T + i`
  and `(s32) T + (i << 6)` all give index first, and every `$tN` after it is another one (155 for each of the four spellings tried).
- **The clamped length.** `len = (f(E) < 1.0f) ? 1.0f : f(E);` with `E` written twice, as a MAX macro does. As `if`/`else` the constant's
  `lui` lands after the reloads (290). `E` in a local costs a frame home (2).
- **The hook's stale float.** `hook(dirX, arg)` for `hook(arg)`: 165.
- A counter for each inner loop: 14. A local for the hook: 2. A local for the quotient stored twice: 2. All are frame words only.

Failed experiments that would otherwise be repeated:

- `(i + 1) == count` with the count read as `*(u8 *) (p + 4)` shares its sum with the loop's step here too (2358 against 339 with
  `i == count - 1` or with the count as a record's member).
- `local_into_float_parameter` in the chain takes the quotients the wrong way (`arg3 = -(arg4 / len) / s`), gains 780 and ends at 3274.
- `m2c_register_counter_suffix_merge` merges the visible flag with the counters, and m2c_temps_written_in_place leaves an
  unread function pointer declared. With both in the chain it stops at 18, because `ido_spill_home_order` finds no order with a
  function pointer among the locals; with that line written `s32 pad;` it gives 0.

What is controlled evidence and what is one function:

One function; the scores are measured. That a decayed row orders the sum base first was known from matrix_base_shift_row_argument.
