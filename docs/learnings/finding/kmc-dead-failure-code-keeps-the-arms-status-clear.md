---
title: A status cleared in an arm where a guard already proved it zero: the failure code was set before the if (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
---

What it looked like: two script comparisons (101 and 102 instructions, N64). After `r = f(..); if (r != 0) return r;` the equal-types arm has
`addu $a0, $zero, $zero`; ours lacks that one instruction, and its neighbours move. Every spelling of `r = 0;` in the arm is deleted, because cse
knows r is zero after the guard (an inline helper and an enum constant too).

The source change: the failure code is set before the test, `r = 9; if (t2 == t1) { ..; r = 0; .. } else { .. return 9; .. }`. Both arms set r
again, so the 9 is dead and no instruction comes of it, but it ends the equivalence and the clear stays. 310 -> 0 and 305 -> 0 (fast judge, then
the app). The matched neighbours write the same thing where the code is read later (`r = 9; if (..) r = 0; if (r == 9) { convert }`), so the
statement is this file's own habit. Look for it in the neighbours first.

Failed: the second half as `if (r == 9) { .. }` instead of `else` (2964: the 9 is then live); a result local of its own for the comparison
(770 / 960); `do { } while (0)` round the calls (1025) or the comparison (750).

The same trick on a copy: `u8 *s1 = 0;` before `s1 = x;` made s1, not x, the register later reads go through (`make_regs_eqv` in cse.c takes a new
register that is mentioned before the block and last mentioned later than the old one). It moved the rows as expected, but the match did not need it.

Library: decomp-repair rule `status_failure_code_before_zeroed_arm`; `prove_chain.py --families all` stopped at 16 and 80 without it.
Controlled: one statement added to each saved best. The mechanism is read in cse.c, not traced in a dump.
