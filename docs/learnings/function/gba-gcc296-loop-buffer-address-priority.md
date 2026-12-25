---
title: A line buffer's address in r8 through a loop: the pointer must be marked before the loop (GCC 2.96, GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 41-instruction Thumb copier that calls three functions
per row on a `u8 line[0x40]`. The target has the counter and cursors in r4-r7, `mov r8, sp` before the loop and the width in r10.
Under 2.96 the buffer's address took r5 and pushed the word count out to r8. The game is GCC 3.0
(docs/learnings/finding/gba-gcc296-frame-address-priority-of-gcc30.md explains the priority).

The source change, and the measured result before and after (scores, the judge used; the app recorded 0 for the function and its copy):

| C | score |
| --- | --- |
| m2c's draft | 790 |
| the buffer read through a pointer set and stepped `++`, `--` just before `do`, inside the `if` | 200 |
| the copies of the parameters dropped | 70 |
| the callees whose results nobody reads declared `void` | 0 |

The match as recorded marks the pointer another way: `p = line; p = src;` first, then `buf = line;` before `do`. cse
still knows the frame address from the overwritten `p`, so it notes the second set. Both are levers for 2.96. A scratch GCC
3.0 `-O2` gives the target's instructions from a plain `while` loop on the array.

Failed experiments that would otherwise be repeated:

- The same steps at the first call inside the loop: 810. The loop optimizer moves the unmarked address out by itself.
- `u8 *a = line; .. u8 *b = a;` before the loop: cse notes the copy, but combine merges the two sets and drops the note, because a
  frame address is not `CONSTANT_P`.
- The calls in a `static inline` helper: the address is written as `sp` at every use and no register is kept.
- 411 mixes of `do { } while (0)` depths on the count and the steps, and about 40 single optimizer flags: none.

What is controlled evidence and what is one function: the note and the live lengths (17 under 2.96, 34 under 3.0) were read in
both compilers' dumps, for one function and its copy. decomp-repair's `thumb_loop_frame_address_before_loop` makes the edit.
