---
title: A loop's step laid out after the epilogue is GCC 2.96's -O2 passes at -O1 (GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O1 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fgcse -fschedule-insns2
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 46-instruction Thumb check that follows a chain
of links. Its loop is `cmp r4, r5; bge END; ...; cmp r0, r6; ble STEP`, and `STEP: adds r4, #1; b LOOP` comes after `bx r1`.
At `-O2 -freorder-blocks` the step sat above the last compare (`adds r4, #1; cmp r0, r6; ble LOOP`): right otherwise, 430.

The rule: the same as gba-gcc296-o2-passes-at-o1-keep-the-constant-arm, for a loop's step instead of a constant arm. At
`-O2` Thumb's `BRANCH_COST` of 1 lets `ifcvt.c` move the one-instruction step above the branch, as the counter is not read
after the loop. At `-O1` the cost is 0 and it stays, so `-freorder-blocks` puts it behind the return. Here `-fgcse` and
`-fschedule-insns2` were the only two `-O2` passes needed (without the first 1995, without the second 870).

The source change, and the measured result before and after (scores, the judge used): the app's judge, the function and its
copy at another address, both recorded as matched.

| Step | Score |
| --- | --- |
| saved best, `s32 max = p[6]; s32 ok = 1;`, `-O2 -freorder-blocks` | 465 |
| `s32 ok = 1;` declared before `max` (their registers, `r6` and `r7`, change places) | 430 |
| the same C, `-O1 -freorder-blocks -fgcse -fschedule-insns2` | 0 |

The saved best with only the profile changed is 35, so the profile is worth trying before any respelling.

Failed experiments that would otherwise be repeated: at `-O2` the loop written with `while`, `continue`, an `else` or `goto`s,
the step placed after the `return`, the counter set or read after the loop, `do { } while (0)` at the body's end, and
`-fno-sched-spec`, `-fno-sched-interblock` or `-fno-thread-jumps` all stay at 430. `__builtin_expect` on the second test moves
the step behind the return but adds a flag for the test's result (570).

What is controlled evidence and what is one function: the flags were switched one at a time on the same C. The rule for
`ifcvt.c` comes from the other entry, not from this function's dumps. The GBA profile probe looked only for a branch back
into the epilogue; it now also takes a branch back to before it, so it judges this profile for such loops.
