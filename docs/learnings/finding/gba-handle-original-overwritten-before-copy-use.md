---
title: old_agbcc swaps a resolved handle with its copy unless the original is overwritten before the copy's first use
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 176-instruction GBA object update. The handle is resolved into `r5` and copied (`adds r6,r5,#0`). The target reads
the first members through `r5` and, after a branch joins, writes the later ones through `r6`. The saved source gave
`r6` first: one register swapped, score 15.

The source change, and the measured result before and after (scores, the judge used):

Copy the resolved handle once, inside a do-while(0). Use the original for the first members. Overwrite the original
with another live value before the copy is first used, and once more after the copy's last use:

    do { c = (Obj *)o; } while (0);
    ...
    if (*slot) {
        s = ((Obj *)o)->sprite; ...
        o = (u32)self;
        c->state |= 2;
        c->value = 0;
        o = (u32)self;
        *slot = 0;
    }

Local judge: 15 to 95, but every row left was `r3` and `r5` exchanged, so the uses were right. `fence_solver.py` then
went from 95 to 0 with two fences on two statements, and the app's judge confirmed 0.

Why: the later overwrite makes the original outlive the copy, so `cse.c` keeps it as the head of the class and does not
rename the first uses to the copy. The earlier overwrite ends the equality, so the later uses stay with the copy. Both
are dead stores and `flow.c` deletes them. `agbcc-r8-without-r7-plain-c-forms.md` uses the same overwrite for `r8`.

Failed experiments that would otherwise be repeated:

- 752 forms of the copy (order, fences, dead bit-16 tests on either variable) without an overwrite: none under 15.
- 775 distinct random inline resolvers in the same place: none under 15.
- With the fenced copy and no overwrite but a plain use of both variables, the two registers are exactly exchanged (25).

What is controlled evidence and what is one function:

One exact function. From the exact source, with its fences: without both overwrites 25, without the first 4265, without
the last 3765, so add the two together. The cse and flow rules are read from the compiler's source and its dumps.
