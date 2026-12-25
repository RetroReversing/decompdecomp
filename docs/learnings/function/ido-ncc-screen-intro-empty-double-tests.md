---
title: A 545-instruction C++ screen-intro update - two double copies of a float parameter need an empty test each, and an embedded object's float method sets its class
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
families: [cpp_embedded_vtable_call_own_class, m2c_float_slot_and_register_one_value, m2c_float_sum_after_arms_above_if, m2c_bitwise_coordinate_words_float_prototype, m2c_call_missing_frame_matrix_argument, m2c_unset_trailing_call_arguments_dropped, m2c_float_temps_of_two_arms_one_local, m2c_call_result_over_address_spill_unnamed]
---

What the function (or case) looked like and the exact compiler and flags:

A 545-instruction N64 update of a selection screen's intro (the flags above): a time parameter `f32` tested against
seven limits, two easing curves, sound emitters started once each, a frame matrix filled by a virtual call, four
objects placed from it. As C (ido-7.1 and ido-5.3) the same body stays at 2783 with the virtual calls' `addu`
operands the wrong way round; NCC's own virtual calls give the target's order (`lh $t7; lw $t9; addu $a0, $t7, $s0`).

The source change, and the measured result before and after (scores of `fast_judge.py`):

- The target converts the parameter to double (`cvt.d.s`) once ahead of the block where the first `time <= 5.0`
  stands and once ahead of `time > 10.0f && !set`, and compares with a double zero that no statement needs. The
  source that gives it has a test of the parameter against a double zero with nothing in it before each of the two:

```c
if (time <= 0.0) { }
if (time <= 5.0) { ...
...
if (time > 0.0) { }
if (time > 10.0f && s->modeSet == 0) { ...
```

  Without both: **2438**; with only the first: **1330**; with both: **0**. What they were (a debug print compiled
  out, an arm whose statements were removed) can't be told from the bytes.
- `y = -140.0f + time * K;` stands above the `if (time <= 5.0)` whose arms don't use it. m2c writes it after the
  arms, where its last instruction is, but the constant's `lwc1` before the branch and its place in `.rodata`
  ahead of the arms' constants say where it was: 7613 -> 3573 on the draft.
- A virtual method called on an object embedded at 0x1B00 of the record, whose table pointer is 0xB0 into it, takes
  one float zero, built as `addiu $a1, $zero, 0x0`. On a class whose methods are declared `(...)` the zero goes as
  a double; the class needs `virtual void v18(f32)`. The call through m2c's raw pointer with an `f32` prototype
  left one row, the `addu`'s operand order.
- An embedded object's virtual method called by its name (`s->camera.setMode(0.0f)`) is bound at compile time, a
  `jal`; through an array element (`s->cams[0].setMode(0.0f)`) or a pointer it goes through the table.
- The frame's words follow the declarations: with the four curve floats declared between the two spilled ones, the
  last seven stack rows go (7 -> 0, decomp-repair's `ido_sp_frame_gaps`).

Failed experiments that would otherwise be repeated:

- About forty other sources for the two double copies, none of them exact: `f64 d = time;` in the block or the
  function, compared or read in the arms; `(f64) time`, `(f32) (f64) time`, `!(time > 5.0)`, `5.0 >= time`; a range
  test `time >= 0.0 && time <= 5.0`; the test repeated; `else if (time > 5.0)` and `else if (time <= 9.0)`; an
  inline function taking two doubles; a `switch` on the comparison; a ladder starting `if (time < 0.0) { } else if`;
  a dead store in the arm (`if (time <= 0.0) { t = 0.0f; }`) or a conditional expression in place of the empty arm;
  the later test nested instead of `&&`.
- The C profiles (ido-7.1, ido-5.3): 2783 both.

What is controlled evidence and what is one function:

The scores with and without each empty test are controlled on this one function. That an empty test of a double
comparison costs no instruction of its own but keeps the conversion alive agrees with
`ido-float-zero-constrained-by-empty-constant-tests.md`. That the original had these very tests is not known.
