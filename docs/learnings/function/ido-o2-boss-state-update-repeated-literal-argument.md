---
title: IDO -O2, a boss state update with signs of C++ that is C: a repeated float argument loaded word by word, and a passed float added after its product (10527 -> 0)
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
families: [m2c_unset_words_inside_float_matrix, m2c_passed_matrix_translation_words, ido_float_mul_two_int, member_self_update_compound, ido_repeated_float_argument_last_as_int, ido_passed_float_addend_after_product_subscript, ido_matrix_translation_stores_ascending, ido_quotient_argument_named_local, m2c_element_object_virtual_call_reread, m2c_member_read_temps_inlined, m2c_comma_byte_member_tested_twice_read_again, m2c_call_results_and_tests_unnamed_frame, ido_sp_frame_gaps]
---

What the function looked like and the exact compiler and flags:

`func_803147B0` of `aero-fighters-assaul` (N64, 482 instructions, saved at 6130): a boss's state update, a seven-case `switch` over six
4x4 float matrices of the frame, with virtual calls through a table. Three signs read as C++: a real `mul.s` by 2.0, one float constant
loaded separately into each argument register, and a passed float added after the product. The `switch` has a jump table, which IDO's C++
front end did not make for its seven entries. It is C. The final source is exact under `ido-7.1` and under `ido-5.3`.

The source change, and the measured result before and after (`fast_judge.py`; the app then recorded 0):

A typed program written from the target compiled to 3633. From there:

| change | score |
|---|---|
| `(randomUnitFloat() - 0.5f) * 2`, the integer 2 instead of `2.0f` (keeps `mul.s`; `2.0f` becomes `add.s`) | 1228 |
| a quotient stored in the record and read back for the call, not kept in a local | 1150 |
| `m[14] = (f32) pz + boss->time * dt`, `pz` a float parameter (also exact: `boss->time * dt + (&pz)[0]`) | 1130 |
| `scaleMatrix(m, 40.0f, 40.0f, 40)` instead of three times `40.0f` | **0** |

With `40.0f` three times IDO loads the constant once and copies it; the target has a `lui` for each argument. One integer among the three
gives that, in any of the three places.

From m2c's untouched draft (10527) the library reaches 0 with the families listed above. The matrices' unset words have to be taken first:
those three steps score 8072, 8072, 8072, so a greedy chain does not find the second and third by itself.

Failed experiments that would otherwise be repeated:

- C++ (`ido-7.1-ncc`): it gives the `mul.s`, the three `lui` and the order of the sum by itself, but not the jump table.
- Integers in two or in all three places of the repeated argument: worse than one (660 and 665 for two, 1015 for three, 1035 for none, at one
  step of the search).
- A spare float local of the function for the quotient passed to a call: 532 -> 2018, because it moves another value's home. A new local:
  532 -> 156.

What is controlled evidence and what is one function:

The scores are measured on this function only. Which spelling the original source had is not known: `* 2`, `40.0f, 40.0f, 40` and the
redundant `(f32)` are what the compiler needs, not what the author must have written.
