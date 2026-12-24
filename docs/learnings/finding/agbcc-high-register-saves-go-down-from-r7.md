---
title: agbcc saves r8-r11 downwards from the highest pushed low register and restores them from r3, so mov r4, r8; push {r4} is hand-written
kind: finding
compiler: agbcc, old_agbcc
evidence: observation
date: 2026-12-24
fix: A Thumb target that saves with `mov r4, r8` after pushing r4-r7, restores with `pop {r4}; mov r8, r4`, or loads from a literal pool shared with its neighbours, is hand-written even when it sets every register it reads and good C comes close.
---

What the function (or case) looked like and the exact compiler and flags:
A GBA game built with `old_agbcc -mthumb-interwork -O2`. A 44-instruction insertion sort of {key, pointer} records looked
like C: ordinary arguments, one call, a proper prologue. It opens `push {r4, r5, r6, r7, lr}; mov r4, r8; push {r4}` and
ends `pop {r4}; mov r8, r4; pop {r4, r5, r6, r7, pc}`.

The source change, and the measured result before and after (scores, the judge used):
No source change. A read-only scan of the program's functions, following branches so pool words are not read as code:

| Shape | 940 matched functions | 207 open functions |
|---|---|---|
| high registers saved down from the highest pushed low one (`mov r7, r8`; `mov r7, sl; mov r6, sb; mov r5, r8`) | 119 | 0 |
| high registers saved up from r4 (`mov r4, r8; mov r5, sb`) | 0 | 9 |
| r8 restored through r3 (`pop {r3}; mov r8, r3`) | 103 | 0 |
| r8 restored through r4 | 0 | 5 |
| a pc-relative load from a pool outside the function | 0 | 56 |

With r7 not pushed the save starts at r6 (`mov r6, r8`). A few of the 56 pool rows are wrong extents of real C: check that
the pool is shared with other functions, not just cut off. A shared pool also explains a small function whose extent holds
twenty words it never loads: the assembler put the pool of the four routines before it there.

Faithful C for the sort, isolated judge, the same under agbcc and old_agbcc: 725 at `-O1` and `-Os`, 2040 at `-O2`, 2250 at
`-O2 -mthumb-interwork`. What stays at `-O1` besides register names is the `mov r7, r8` save, the r3 restore, the
`cmp` after `subs` (agbcc-always-compares-before-a-branch) and `cmp r0, #1; bls` for the target's `cmp r0, #2; bcc`.

Failed experiments that would otherwise be repeated:
Some 26 submitted attempts and about 1500 generated variants of that sort, by several agents; the best was 315, without interworking.
`cmp #imm; bcc` alone is a weak sign: three matched functions have it.

What is controlled evidence and what is one function:
The counts are one game's; the compiler's source was not read for this entry. The compiles are one function's.
