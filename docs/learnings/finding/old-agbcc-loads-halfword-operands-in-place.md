---
title: old_agbcc loads a halfword operand in place (ldrh r7,[r7] then ands): judge under it first
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: a 340-instruction GBA envelope stepper with
two loops over channel records. The saved profile was agbcc -O2 with a best of 2925 from an m2c draft. The target loads
u16 operands over their own address, in any register: `ldrh r7, [r7]` then `ands r0, r7`, and `ldrh r5, [r7]`. old_agbcc
folds the zero-extended load into the operation, so reload does the load; agbcc keeps a separate extension.

The source change, and the measured result before and after (scores, the judge used): typed records written from the
listing, with the index, flags, level and volume pointer at function level and shared by both loops, scored 5675 under
agbcc and 5190 under old_agbcc. Moving the channel pointer that the two active arms share to function level as well (the
other arms keep a block-local one) scored 0 under old_agbcc and 5280 under agbcc. Scored by the standalone judge; the
app then recorded the match with old_agbcc for that function only.

Failed experiments that would otherwise be repeated: the same locals declared in each block reached 3230 under agbcc,
better than either later draft there, so following agbcc's score leads away from the match. `setup.py try` judges only
under the saved profile; send the source with the other compiler through `suggest`.

What is controlled evidence and what is one function: one function. The exact source was judged under both compilers.
