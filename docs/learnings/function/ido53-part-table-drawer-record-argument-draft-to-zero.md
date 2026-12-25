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
| `T[p->id]` for the byte sum (`m2c_pointer_table_sum_subscript`, widened to a field as the index) | 47 |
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
