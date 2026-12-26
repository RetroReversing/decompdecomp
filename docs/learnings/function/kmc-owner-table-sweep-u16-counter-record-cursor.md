---
title: In a guarded sweep over records the cursor biased to a member is the loop pass's, and the masked word counter a u16 (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 39-instruction N64 sweep: a call's result less a constant is a limit, then each 16-byte record of a table with a `u16`
count is tested on three members and passed on by number. m2c read the target literally: `p = BASE + 4;` above
`if (COUNT != 0)`, reads at 4, -2 and 0, a word `i` used as `i & 0xFFFF` (`andi $v0, $s1, 0xFFFF; sltu`), both stepped at the
bottom. Its rows: the counter's `move $s1, $zero` after the `jal` where the target has it in the prologue, and the
count and the table pointer in each other's order and registers (`lhu $v1; lw $v0` in the target).

The source is the plain loop: `for (i = 0; i < t->n; i++, e++)` with `u16 i` and `e = t->e;` (0 at the first compile;
also with typed records dropped and the draft's own field reads kept).

From the searched best (305), app's judge in isolation, then the app (0):

- the `for` with a `u16` counter, the cursor left at the member: 1251
- the member offsets counted from the record alone: 775
- both, the counter left a masked word: 12
- all three: 0

Not the source: subscripts `t->e[i].x` with `u16 i` (3128); the cursor stepped at the end of the body with `i = 0` before
the call (860).

`prove_chain` over every family reached 60 from the best in 400 variants. decomp-repair rule
`m2c_member_cursor_masked_counter_tail_step_for` does it in one step from the goto, label and do-while forms; the form with a
step in every arm is `m2c_member_cursor_masked_counter_shared_step_for`. One function; the scores of the parts are controlled.
