---
title: An N64 stage command interpreter (29-label switch) from m2c's draft to 0, payload words read at the target's width (IDO 5.3 -O2)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 276-instruction interpreter (`func_802F8CD0`, now `runScriptCommand`, aero-fighters-assaul): `lbu $a2; sltiu; jr` through a jump
table, one short arm a command, most of them one call with a field of the command, and `return 1` shared at the end. It was filed
under IDO 7.1 with a best of 5253. The sign of IDO 5.3 here is a halfword argument narrowed through a fresh temporary:
`sra $a2, $a3, 16; sll $t5, $a2, 16; sra $a2, $t5, 16`, where 7.1 writes `sll $a2, $a2, 16; sra $a2, $a2, 16`.

A typed rewrite read off the target scored 1835 at the first compile (1545 under 7.1) and 0 after a few choices of locals. The same match
from m2c's untouched draft by the library, each step the best of its round (the app's judge, 5.3):

| step | score |
|---|---|
| draft | 11983 |
| a payload m2c typed `s16` read as the target loads it, `f32` or `s32` (`m2c_halfword_field_read_as_target_width`) | 8528 |
| a word's two halves as `s16` locals of the call's block (`m2c_word_halves_arguments_halfword_locals`) | 7163 |
| `block_N: return 1;` in the middle of the switch: arms `break`, the idle labels last, one `return` after (`m2c_switch_shared_return_arm_to_tail`) | 5928 |
| three float products passed as words before a last pointer (`m2c_bitwise_float_call_arguments`) | 4823 |
| the `!=` ladder as a three-case `switch` (`nested_ne_nonzero_three_case_switch`) | 3690 |
| `0, 0` to a callee that takes floats, `mtc1 $zero; mfc1 $a1; mfc1 $a2` (`prototype_int_parameter_float_zero_mfc1`) | 3185 |
| `(s8)` off an unsigned byte argument (`m2c_signed_cast_of_byte_argument_dropped`) | 2695 |
| `s32` and `u8` locals for two byte arguments, one narrowed to `s16` (`m2c_byte_fields_arguments_int_and_byte_locals`) | 2275 |
| the switched byte read in the `switch` and in `default`, no local (`m2c_switch_selector_reread_in_default`) | 2085 |
| a byte argument read before the call (`byte_argument_local_on_call_line`) | 1965 |
| `now() - p->f` in an `f32` local before the call (`m2c_double_difference_argument_float_local`) | 1890 |
| the shared constant as an array's first element, last factor (`shared_float_extern_first_element_last_factor`) | 1875 |
| the lost `0` of a callee known as `(void)` (`target_call_arity`) | 775 |
| `v = 0; if (c) { v = 1; }` as `if`/`else` (`default_into_else`) | 5 |
| the parameter's fields as members of one record (`struct_retype_raw_offsets`) | 3 |
| m2c's float, spill and vtable temporaries gone, the matrix `f32 sp6C[16]` under three scalars (`m2c_float_result_temps_and_matrix_slot_frame`) | 0 |

The new and widened rules are decomp-repair #5696.

- **Which operand of `mul.s` a shared float constant takes** does not follow the source for a scalar: `K * x` and `x * K`, with a literal,
  a local or `extern f32 D`, all gave `mul.s $ft1, $ft0, $fv0`. `x * D[0]` with `extern f32 D[]` gave the target's `mul.s $ft1, $fv0, $ft0`;
  `D[0] * x` gave it only when `x` is a record's member, not a cast read.
- **Every declared scalar has a frame word**, block locals too. The matrix is right only when the number of scalars above it is, so the last
  step's edits move the same three rows each (3 -> 5 alone) and must go together.
- `lbu $a1; jal; addiu $a0` after a fallthrough label is a byte local set before the call; with the read in the argument the load takes the slot.

Failed experiments:

- `s32 v` holding the word whose halves are passed: `$a2`/`$a3` narrowed in the other order (11 at best); the field read twice, each half in its
  own `s16` local, is exact.
- The three angles read into locals before the products: 837 against 29.
- The exact source under IDO 7.1 with the same flags: 715.
