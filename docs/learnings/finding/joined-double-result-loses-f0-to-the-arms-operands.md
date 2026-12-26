---
title: A double local that joins two arms' results loses $f0 to the arms' own operands; a return in each arm gives it back (30 -> 0, twice)
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: two N64 table lookups for arc sine and arc cosine (94 and 97
instructions, the flags above). Each clamps an `f32` to -1..1, scales it by 4095, converts it to an unsigned index and reads a `u16` table,
one arm for a negative argument and one for the rest. The saved C ended both arms with `r = ..;` for an `f64 r` and then `return (f32) r;`.
Only `$f0`/`$f2` rows differed, on `ldc1`, `mtc1`, `cvt.d.w`, `mul.d` and `sub.d`.

The source change, and the measured result before and after (scores, `fast_judge.py`, then the app):
- `return (f32) (..);` in each arm instead of the joined local: 30 -> 0 in both functions, nothing else changed.
- The step before it: the conversion written out by hand (`if (t >= 2147483648.0f) { i = ((s32) (t - 2147483648.0f) | 0x80000000) & 0xFFFF; }
  else { i = (s32) t & 0xFFFF; }`) is `(u16) (u32) t`: 2000 -> 30 (families `mask_local_retype`, `unsigned_conversion_arms`).
- decomp-repair rule `float_join_result_arm_returns` (#6659) does the last step; those three families alone take both from 2000 to 0.

Why: `r` lives across blocks, so global.c allocates it after local-alloc, which had already given `$f0` to block-local operands
(`explain_regs.py`: the pseudo is global with a priority of 1.33, "$f0 is live across it"). It gets `$f2`, and the arm's registers swap.

Failed experiments that would otherwise be repeated: `(u16) (u32)`, a `u16` index, a mask at the subscript and a separate `f32` for the
product all give the same 30. Of the library's other families `commute_factor` gives 15 and then stops (282 children); in the first
function only, `fence_statement_deep` also reaches 0, with a fence the plain source does not need.

What is controlled evidence and what is one function: the one change moves both functions to exact bytes. Both are twins from one file.
