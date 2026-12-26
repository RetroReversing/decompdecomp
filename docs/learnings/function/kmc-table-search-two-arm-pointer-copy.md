---
title: kmc table search two arm pointer copy
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: observation
date: 2026-12-26
---

A 51-instruction table search: a loop over 0x10-byte records of `s16` bounds with a 16-bit counter (`andi $v0, $t0, 0xFFFF;
sltu`) that returns the first hit or remembers the best one. KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`.

The source change, by the app's judge: m2c's goto loop with two exits and a second cursor (780) became
`for (i = 0; i < N; r++, i++)` with `u16 i` (525), then `if (best == -1 || b->y < r->y) { best = i; b = r; }` became
`if (best == -1) { best = i; b = r; } else if (b->y < r->y) { best = i; b = r; }` (0). GCC merges the equal arms again, so
only the registers and offsets move.

Why the arms matter: with one `b = r;` in the loop, the `.loop` dump lists that copy as an induction variable of its own
and combines every member address with it (the second cursor starts at `r`, and `b` is copied from it). `loop.c` skips a register
flagged `may_not_optimize`; with `b` set in two places the target's cursor at `r + 2` comes out and `b` is copied from `r`.
The symptom is `addiu $a3, $t1, 2` in the target against `move $a3, $t1`, with every offset 2 too large.

Failed: `i++, r++` (1295: the two last `addiu` swap); an indexed `D[i]` (2200); the table as `s16 *` (525, no change);
splitting the arms while the goto loop stands (830).

One function. The repairs are decomp-repair's `m2c_u16_table_search_two_exit_loop_for` (780 -> 525) and `or_arm_split` (-> 0).
