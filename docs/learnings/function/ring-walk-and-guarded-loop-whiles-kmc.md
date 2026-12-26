---
title: KMC GCC animation steppers and a cell test: guarded loops are whiles, floors ternaries, bounds s16
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three neighbouring functions of an N64 game, each written once from the target with typed records; the app judged all exact.

**An animation frame stepper, 148 instructions (4635 -> 0).** The frame wraps in a loop inside `if (n > count - 1) { if (loops) ..`.
As `do { .. } while (n > count - 1);` it judges 550, as a `goto` loop 140, as `while (n > count - 1) { .. }` 0: the target
computes `addiu $v0, $t0, -1` again before the loop's `slt; bnez`, where the do-while's is hoisted or shared. The floor before it is
`n = x >= 0.0f ? (s32) x : (s32) x - 1;` (`c.le.s; bc1t; trunc.w.s; subu`): a borrow flag `(s32) x - k` leaves 15 with the
`while`. `mtc1; bgez; cvt.d.w; ldc1; add.d` is an unsigned difference converted to float, once in each arm of a choice of double factors.

**A point-in-cell test, 95 instructions (5470 -> 0).** The four bounds are `s16` locals set from floats (`trunc.w.s; sll; sra` where
they are tested), not `s32` with `(s16) (s32)` casts (2475 with that change alone). The bounds are set x0, y0, x1, y1; set x0, x1, y0, y1
the same source judges 1530.

**The root motion summed over the frames passed, 198 instructions (5420 -> 0).** m2c's `t & -(n >= t)` (`slt; xori 1; negu; and`)
is `i++; if (i > n) i = 0;`, and its `t & 0x8000` test is `if (i < 0)`. The sums start before the first step. Then `-(f32) k.x`
(not `-k.x`: 1160 against 600) and `(f32) k.x * 0.00390625` for `cvt.s.w; cvt.d.s` (without the cast `cvt.d.w`).
`out->x = out->z = 0.0f;` stores the zero from a float register; two statements were 600 worse.

decomp-repair rules from these: `guarded_retest_loop_as_while`, `float_floor_borrow_flag_ternary`,
`unsigned_ladder_scaled_product_arms` (#6818), `halfword_cast_word_locals_narrow` (#6823), `ring_walk_wrap_mask_as_while`
(#6843). With them `prove_chain` goes from the saved best to 0 for the last two functions.
