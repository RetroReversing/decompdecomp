---
title: a camera corner routine exact at the first compile, a flag's constant copies with a goto into the else, and a flag whose 1 is reused by a compare
kind: function
compiler: KMC GCC 2.7.2 -O2 (gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2)
evidence: verified
date: 2026-12-26
---

What it looked like: 931 instructions, the largest of a file's camera routines (docs/learnings/function/kmc-camera-corner-points-one-record-whole-arms.md
and the three after it). Points stored in two arrays indexed by a halfword counter behind them, `lui; addiu %lo(n); addiu -0x2C0`, a
flag masked again in branch slots (`andi $v0, $s5, 0xff` after `bnez`), and a masked compare joined to a flag by `and`. The saved
best (54414) was m2c's draft.

The source (app's judge): written once from the target with the matched neighbours' record, prototypes and arms, 0 at the first
compile. The size was no obstacle: most of it is the neighbours' text.

- `T.a[T.n].x = T.b[T.n].x = v;`, the second store in the listing being the outer one; whole store runs in each arm.
- `u8 done; done = 0; if (..) { done = 1; .. } if (!done) { .. }`: with `s32 done` 515.
- `if ((ok != 0) & ((w->flags & 3) == 0))`: with `&&` at both tests 1575.
- **The width of `ok` matters here**, unlike in kmc-camera-corner-loop-flag-compared-and-vector-in-block.md: `u8 ok` 0, `s32 ok` 105. `ok = 1` is
  followed by `if (side == 1)`; a word flag already holds that 1 and cse compares with its register (`bne $v0, $s0`), a byte is another
  machine mode and the target loads the 1 afresh (`addiu $v1, $zero, 1; bne $v0, $v1`).
- `s16 side`, though its callee returns `s32` (`s32 side` 1440).
- Changed nothing: the passed vectors and the pointer declared at the top or in the blocks that use them.

From m2c's draft: the globals as one record (by a script; the repair list has the module request) 27548, then the library alone:
`parallel_member_arrays_store_chained` 17383, `join_tail_arm_inline` 13179, `arm_value_use_inline` 9871, `join_tail_arm_inline` 7776,
`arm_store_tail_run_into_both_arms` 6287, `stack_argument_records` 4653, `flag_and_masked_compare_not_short_circuit` 3464,
`m2c_constant_flag_sets_goto_else_tested_in_place` 2671 (new, decomp-repair #7397), `tail_statement_into_arms` 2142, `else_single_arm_swap`
twice 1502, `m2c_temps_written_in_place` 1272, `constant_local_narrow` 1077 (the byte flag), `sibling_call_arity_normalize` 972,
`delay_slot_duplicate` twice 37, `sp_offset_scalar_to_array` 0.

The new rule's shape: `if (C) { s = 1; .. v = 1 & 0xFF; if (A) { v = 1 & 0xFF; if (B) { ..; goto L; } } } else { L: v = s & 0xFF; } if (v == 0)`
is one test, `if (!s)`. Without it the chain stopped at 1111.

One function; the figures are controlled (one aspect undone from the exact source). The cse reading of the 105 is from the rows, not a dump.
