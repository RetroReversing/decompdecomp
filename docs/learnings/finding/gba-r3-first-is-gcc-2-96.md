---
title: Thumb scratch values in r3 first are GCC 2.96's, not agbcc's (GBA)
kind: finding
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a GBA cheat device's Thumb code, its project set
to `agbcc -mthumb-interwork -O2`. A setter (load a global pointer, store the argument at 0x78) had every instruction
right and one register wrong in three rows: `ldr r3, =G; ldr r3, [r3]; str r0, [r3, #0x78]` in the target, `r1` in ours
(score 15). `agbcc`, `old_agbcc`, `agbcc-fe8j` and `prodg-gba-2.95.2` all give `r1`.

The source change, and the measured result before and after (scores, the judge used): no change to the C, only the
profile: `camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi`, 15 -> 0 in the app's judge.

The rule: GCC 2.96's `config/arm/arm.h` has `REG_ALLOC_ORDER` 3, 2, 1, 0, 12, 14, 4, ..., for Thumb code too. agbcc's
Thumb compiler (its `gcc/` folder) defines no such order, so it takes registers from r0 up. A leaf whose first scratch
value is in r3 while r1 and r2 are free is therefore a compiler question before it is a C one.

`-mthumb` is required (without it `camelot-gcc` builds ARM code and the score is far worse). `-fcall-used-r4`, in
`camelot-gcc`'s default flags, is Camelot's own convention: leave it off for a game that pushes r4.

Failed experiments that would otherwise be repeated: `agbcc` at `-O1`, `-O3` and `-Os` keeps the 15. A raw m2c draft
judged under both profiles does not tell them apart: a 26-instruction function's draft scored 780 under agbcc and 1060
under GCC 2.96. Compare them on a near miss with only register rows.

What is controlled evidence and what is one function: the register order is read in both compilers' source. Exact are
this setter (app) and its copy at another address (isolated judge). That the whole game was built with GCC 2.96, or with
a later GCC of the same order, is not shown: some of its functions are matched under agbcc.
