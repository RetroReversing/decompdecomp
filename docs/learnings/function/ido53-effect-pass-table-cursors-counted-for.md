---
title: An effect-record pass: three table cursors are one counted for, and 2 * f() keeps the mul.s
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function looked like: a 158-instruction N64 pass over effect records. On its first call it fills three tables
of five float pairs (a random turn, an identity matrix, a rotation, three corners through the matrix); then it goes
through the records, prints a message for a bad type and makes a virtual call (`lh`, `lw`, `jalr`) on each live one.
The saved best was 2789 after 66 attempts, a search output of m2c's draft.

The source change (the app's judge, `fast_judge.py`, then `compile_and_diff`): typed C written from the target scored
7831 at the first compile, 1092 with an `s32` loop counter and the callee's prototype, 17 with `2 * f()`, 0 with the
last local moved below the arrays. The profile was already right. What each shape is worth, undone alone in the exact source:

| shape | undone |
| --- | --- |
| `for (j = 0; j < 5; j++)` over `T[j]` with an `s32` counter; `$s1`, `$s3`, `$s4` stepped by 8 and `bne $s1, $s5` are IDO's | `s16` counter 3932; a do/while left at the end symbol's address 5 |
| `2 * f()`: the 2.0 is built once in `$f28` and multiplied (`mul.s`) | `f() * 2.0f` is `add.s $f4, $f0, $f0`: 1050 |
| the record getter takes `s32`, though its own C has `s16`: no `sll`/`sra` before the `jal` | 635 |
| the message call has three arguments; the record only lives in `$a3` (`or $a1, $a3, $zero`) | with it as a fourth: 375 |
| locals: `s32` words first, `f32 mtx[16]`, `Vec3f v`, one more word below | that word above the arrays: 17, stack rows only |

`ido-7.1` with the same flags gives 10 for the exact source.

m2c's untouched draft reaches 0 by library steps (`prove_chain.py --combine 10`, picked families): 7260,
`float_literal_global` 5003, `m2c_passed_float_triple_frame_vector` 3617, `m2c_three_table_cursors_end_symbol_for` 2111,
`ido_float_mul_two_int` 1173, `narrow_parameter_prototype_unprototyped` 558, `m2c_message_call_repeated_last_argument`
183, `m2c_frame_float_read_before_reset_in_place` 21, `loop_float_literal_inline` with
`m2c_address_only_frame_matrix_slots` 17, `ido_spill_home_order` 0. The four `m2c_` rules other than the matrix one are
new, and that one is wider (decomp-repair #5763).

Failed experiments that would otherwise be repeated: m2c's cursors kept as byte pointers stop at 1394 with everything
else in place (183 with the subscripts): the loads and stores round each call come out in another order. m2c's own cursor
type is a word, so its `+= 8` steps four times too far and no spelling of the body can help before that is fixed.

What is controlled evidence and what is one function: each row of the table was undone alone in the exact source. The
chain is one draft; `m2c_passed_float_triple_frame_vector` was also judged on 25 other drafts of the game (18 improve,
2 stay, 4 get worse, one does not compile either way).
