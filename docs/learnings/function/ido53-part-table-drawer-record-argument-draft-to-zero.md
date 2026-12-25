---
title: An N64 part-table drawer that passes a 64-byte matrix by value, from m2c's draft to 0 (IDO 5.3 -O2)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 197-instruction function (`func_802168C4`, aero-fighters-assaul) that walks a model's part table, converts each part's fixed-point
matrix, pushes it and calls a test on it. It was filed under IDO 7.1 with a best of 6190; the block copy through `$at` names IDO 5.3.
A typed rewrite after a matched sibling (`findHitInChannel`) scored 73 at the first compile, then 60 with the counters declared above the
matrix, then 0 with the inner loop on one line. The same match from m2c's untouched draft by the library, each step the best of its round:

| step | score |
|---|---|
| draft (`M2C_MEMCPY_ALIGNED(sp + 8, ..)`, `subroutine_arg2`: does not compile) | - |
| the copy and the two unset words as a record passed by value (`m2c_block_argument_by_value`) | 5895 |
| the matrix and its translation words as `f32 spA8[16]` (`m2c_passed_matrix_translation_words`) | 3921 |
| words in `$a2`/`$a3` moved to `$f24`/`$f26` and back are `f32` (`m2c_word_parameters_passed_on_as_floats`) | 2152 |
| the goto loop as a `for` with `continue` and `break` (`m2c_goto_counter_last_pass_break_skip_continue_for`) | 1726 |
| `if (A \|\| (v = 1, B)) { v = 0; }` as `if`/`else` (`m2c_or_comma_one_flag_if_else`) | 343 |
| one shared store as `/=` and `*=` in the two arms (`m2c_float_member_scaled_in_arms_shared_store`) | 146 |
| `T[p->id]` for the byte sum (`m2c_pointer_table_sum_field_index`) | 47 |
| the inner count on one line (`guarded_do_while_second_counter_one_line_for`) | 27 |
| the row offset and the element's second address written in place (`m2c_row_offset_temp_in_place`) | 13 |
| `ido_spill_home_order` | 0 |

- **A record that starts at `$sp + 8` after one pointer argument is 8-byte aligned.** The SDK's fixed-point matrix has a 64-bit member;
  the callee's own matched C may show the same argument as an `s64` whose address it takes.
- **The skip test must be a `continue`.** With the body wrapped in `if (f || !(B)) { .. }` IDO 5.3 hoists the address of a global written
  inside the loop into the saved register that should hold the part table (2142; with the `continue` alone changed, 136).
- **The body's `k--` and the `for`'s `j++` belong on one line** in `for (j = 0; j <= n; j++) { f(); k--; }`: over three lines `slt` is
  scheduled before the second `sll` (60). `j++, k--` in the header exchanges the two temporaries (20).
- **Both m2c temporaries of the row must go**: with either one left, none of the 12 places tried for the matrix among the
  declarations was exact (14 at best, the frame 8 bytes too large).

## A third twin, a zone test over the same part table (201 instructions)

`terraHitTestSubObjs` stood at 2683 under IDO 7.1 (2402 under 5.3) through several sessions that tuned the saved best's stack slots. Written
from its matched siblings instead (`sobjHitModelParts`'s matrix part, `findHitInChannel`'s test and early return), it was byte-identical under
ido-5.3 at the first compile; the same C scores 490 under ido-7.1.

- **Take the frame's words from the sibling too.** With one word local fewer above the matrix the score is 15. The word is the matrix
  slot kept in a local before the call, `slot = getCurrentMtxSlot(); res = f(x, y, z, slot, part);`, as `hitTestInstance` has it.
- **From m2c's draft to 0 by the library**: `m2c_block_argument_by_value` 5377, `m2c_passed_matrix_translation_words` 2531,
  `m2c_temps_written_in_place` 2286, `m2c_float_member_scaled_in_arms_shared_store` 2089,
  `m2c_goto_counter_last_pass_break_skip_continue_for` 2046, `m2c_or_comma_one_flag_if_else` 267, `byte_local_widened_masked_assign` 147,
  `m2c_pointer_table_sum_field_index` 48, `guarded_do_while_second_counter_one_line_for` 28; then `m2c_row_offset_temp_in_place` and
  `m2c_home_copies_of_saved_value_dropped`, `ido_sp_frame_gaps` 2, `ido_spill_home_order` 0.
- m2c wrote this loop with two labels in its last test (`if (v >= n) { block_22: v = 0; goto block_23; } goto loop_2;`), which the goto rule
  did not read until decomp-repair #6178.
- **The row offset's temporary and the second name of the table pointer change nothing alone** (28 with either gone), so a greedy
  `prove_chain.py` stops at 28 or 15: apply both by themselves, then run the frame families.
