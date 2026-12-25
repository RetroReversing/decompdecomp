---
title: IDO 5.3 -O2: a flag preset above a guard is the guard's else, a constant in $s1 shares the pop count's local, and a saved word is flagged with |= (m2c's draft to 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 261-instruction N64 entity model drawer (`aero-fighters-assaul` `func_8021C5AC`), recorded under `ido-7.1`, best 4876: the sixth of the
family in ido53-entity-model-drawer-matrix-row-and-clamped-length. It walks the same 0x24-byte nodes, but caches each node's matrix
handle in a table (a `G_MTX` packet when it is there, else a list entry and a push), and can set a bit in each display state for one call.

The source change, and the measured result before and after (`fast_judge` under ido-5.3, then the app's own record, 0):

Written by hand from the siblings' record types and loop forms, one edit at a time:

| Edit | Score |
|---|---|
| first compile, the visible flag as `visible = 1; if (i < 32) { .. }` | 2486 |
| the flag set in the guard's `else` arm: `if (i < 32) { if (A) v = 0; else v = 1; } else { v = 1; }` | 1935 |
| the packet's parameter (`6` or `4`) in the pop count's local | 6 rows |
| `state->w[0] \|= K;` for `state->w[0] = saved \| K;` | 0 |

The exact source scores 1745 under ido-7.1.

From the draft the library alone gets to 0 (* = new or widened in decomp-repair #5780):

| Step | Score |
|---|---|
| m2c's draft, after the app's own compile-error repair (`*(s32 *)` on a word global's sum) | 6819 |
| preset_flag_nested_guard_else_arm * | 5964 |
| m2c_masked_byte_parameters_u8 | 4865 |
| m2c_scaled_call_argument_record_subscript | 4336 |
| m2c_word_global_scaled_temp_subscripts * | 3727 |
| matrix_base_shift_row_argument | 3252 |
| m2c_field_pointer_scaled_index_subscript (widened *) | 3107 |
| m2c_ido_record_walk_goto_break_continue_for (widened *) | 2974 |
| m2c_arm_constant_web_into_register_temp * | 1725 |
| m2c_element_address_temp_fields_subscripted | 956 |
| unset_result_assigned_from_call (widened *) | 618 |
| global_packet_typed_postincrement (widened *) | 593 |
| m2c_spill_copy_offset_frame_fold | 574 |
| m2c_walk_count_byte_reread_loops_for * | 85 |
| m2c_suffixed_webs_one_local | 10 |
| callback_table_local_inlined with parallel_block_local_merge (a pair: `--combine 10`) | 7 |
| m2c_element_word_flagged_for_call_restored * | 0 |

What says so in the target:

- **The guard's `else`.** Both arms of the inner `if` have a branch of their own, the second (`b L; addiu $s5, $zero, 1`) to the very next
  instruction, and the same constant stands above the guard's branch.
- **The shared local.** A constant that dies before the next call sits in a saved register (`addiu $s1, $zero, 6`), which only a
  variable that lives across a call elsewhere explains. With a local of its own it takes `$a0`, the walk's stepped offset takes
  `$fp` in place of its frame slot, and nearly every row differs (1935).
- **`|=`.** With `saved | K` the saved word and the scaled counter exchange `$s1` and `$s2`, six rows and nothing else.

Failed experiments that would otherwise be repeated:

- The flag as a ternary: 2220. The guard turned round (`if (i >= 32) { v = 1; } else if ..`): 2581.
- The parameter in the inner loops' counter: 26 rows. The saved word in the matrix index's local gives the right registers but
  a frame one word short (17 rows); an unused word after the first local closes that too, so it is no evidence for the pad.
- The flagged word written `*(s32 *) &(states)[j]`: 391 against 10 for a member or a decayed row, because the address is shared with
  the call's argument.
- The walk's count written as the member while the inner loops are still guarded do-whiles: worse (3728 -> 4194).

What is controlled evidence and what is one function:

One function; the scores are measured.
