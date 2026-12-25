---
title: IDO 7.1 ncc: a product of two float literals the target computes, and a 12-word hole in the frame, name twelve constants held in locals
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
families: [ido_unfolded_literal_product_limits_in_locals, m2c_shared_product_split_test_chain, m2c_unset_word_inside_float_matrix, m2c_format_call_float_guess_doubles, ncc_byte_global_argument_first_local, m2c_shared_values_named_once_unnamed]
---

## Case

`checkCarrierTrap` (was `func_80298AB0`, 302 instructions) in an N64 C++ game: a position and three angles taken from a matrix, five
distances to a goal, a debug print when all are within five times their limits, the landing when all are within the limits. Saved best
6272 under `ido-7.1`. It shares its fade setter with `updateVehicleIntroState`, a C++ match, and is C++ too. Signs in the target:

- `mul.s $fv0, $fa1, $fv1` of 6.0 and 5.0, both loaded as constants (also 4.0 * 5.0 and 10.0 * 5.0). IDO's front ends fold a product of
  two literals, so at least one was a variable; uopt copies a local's constant to its uses but does not fold the float product.
- 12 words of frame between the 4x4 matrix (0xBC) and the first named float (0x88) that no instruction touches. NCC gives a local that
  is used a home even when uopt replaces every use by a constant. Twelve: one lowest height, five goals, five limits, one factor.

## Source change and measured result

Typed from the target as C++ (`fast_judge.py`; the 0 is the app's own):

| source | ido-7.1-ncc |
|---|---|
| literals in place (`dx < 6.0f * 5.0f`), records, real virtual calls, the fade through nested inline methods | 4952 |
| the twelve constants as locals declared after the matrix, 57.29578f for a mistyped 57.2958f | 44 |
| the three scaled angles in locals between the second and third distance (3 words of the frame) | 59 |
| `u8 mode; mode = sGameMode; f(mode);` for `f(sGameMode)`, declared in its block: `lui $v0; jal; lbu $a0, %lo($v0)` right | 44 |
| the same local declared at the function's head | 0 |

Rows of the frame alone can score worse while the layout gets closer: 59 was one word off, 44 before it three.
`ido-5.3-ncc` gives 0 as well: nothing here tells the two back ends apart.

## From m2c's draft

It does not compile: m2c wrote stray float registers into the calls of an undeclared print function. Under NCC, each step judged:
the C++ form by hand (`extern "C"`, casts to pointer parameters) 10121, `cpp_field_difference_nested_setter_methods` 9966,
`cpp_vtable_slot_calls_as_virtual` 9944, `m2c_unset_word_inside_float_matrix` 8004, `ido_prototype_float_zero_register_argument` 7034,
`branch_choice_ternary` 4974, `ido_unfolded_literal_product_limits_in_locals` 1646, `m2c_shared_product_split_test_chain` 59,
`m2c_shared_values_named_once_unnamed` 54, `ncc_byte_global_argument_first_local` 41 (decomp-repair #5807). The last 41 are the
declarations' places alone: constants under the matrix, the angles' temporaries in the 3-word hole, the distances in their block and
one pointer in the innermost, by hand 0; on the repair list.

## Failed experiments

- `s32 mode`, `unsigned mode`, a pointer to the global, an inline getter, a record's member: all leave `lui $a0; lbu $a0, %lo($a0)`.
- The chain of five tests as two nested ifs, as m2c has it: 1633, against 46 as one chain (stack rows only); 4.0 then loses its register.
- Reading the fade fields plainly in the setter's argument, or in the call before it: 513 and 438.

## Evidence level

One function. The matrix-word rule was closer on eight of ten other drafts of the game, the same on one, worse on one.
