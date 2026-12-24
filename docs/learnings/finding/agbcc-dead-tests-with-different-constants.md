---
title: never-true tests as allocation tools: one constant per test, dead arms as weight, and bases kept past an add
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A test that can't be true (`(u16)x & 0x10000`, or `(s32)h < 0` when `h` came from a halfword load) is removed only in
combine, after flow has computed liveness and cse has run. It writes no code, but five things about it change registers.
Each was measured with the app's judge on two GBA functions, one of 260 instructions (70 to 0, matched in the app) and
one of 80 (15 to 0 in the local judge only).

1. **One constant per test.** Two or more tests on `0x10000` share the constant: cse or loop.c gives it a saved register
   (an extra push, 2670). Another bit above the halfword costs nothing: `(u16)t & 0x20000` gave 0 in the same place. In
   a resolver, `h = *(u16 *)h; if ((s32)h < 0) h = 0; h += base;` needs no constant at all and keeps `ldrh r1, [r1]`.
2. **A copy cse must not merge.** `f = call(); t = f; if (f)` compares the call's own register (`cmp r0`) where the
   target compares the copy (`cmp r1`). `if ((u16)t & 0x20000) f = 0;` before the test sets one of the two in its arm,
   so cse stops treating them as equal: 5 to 0. (decomp-repair rule `thumb_call_result_copy_dead_test`.)
3. **A base kept past an add moves the reload register.** `movs r7, #0xd0; lsls r7, r7, #8; adds r0, r3, r7` against our
   `r1`: reload takes the next free spill register, so in the target `r1` was still live at the add. The table's base
   was in it. Hold the base in a local, compute the limit, then test the base in a dead test. Its value must be unknown
   to cse, or cse folds the test: a constant address needs a first dead test whose arm changes it
   (`if ((u16)y & 0x10000) tb++; lim = y + 0xD000; if ((u16)tb & 0x10000) y = tb;`). 20 to 5. The labels also end cse's
   path, so a member pointer read before and after them needs a local of its own (1030 without it).
4. **A dead arm is weight.** An assignment in the arm counts as references for global.c. `if ((s32)o < 0) { do { do {
   o = (u32)an; } while (0); } while (0); }` raised a loop's address local above the base local, where fences on real
   statements could not: loop.c hoists an invariant statement out of its fence. 15 to 0.
5. **A dead store extends a name's last use.** cse prefers the name whose last mention comes later. `t = 0;` after the
   last use of `t` made cse write `t` for the call result, which kept r0 live and gave the constant 1 its `movs r2`
   (1755 to 30). In the final source the test of point 2 does this job and the store is not needed.

Failed: a dead test inside the resolver when the function also holds a copy of its parameter (`self = a`). The inner
label ends cse's path and the two stop being merged, 4600 and up. Holding the slot address in a local and using `a` in
the first half and `self` in the second brought that to 1755.
