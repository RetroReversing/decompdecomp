---
title: agbcc stores through a copy of a cursor when two cursors share one 8-byte local
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-27
---

What the function (or case) looked like and the exact compiler and flags: two sibling GBA functions (84 and 92
instructions, `agbcc -mthumb-interwork -O2`) that draw a number's digits in two rows of a tile map, one cursor per row. The
target stores through a copy and then steps the cursor itself:

    adds r0, r4, #0 ; strh r1, [r0] ; adds r4, #2 ; adds r0, r5, #0 ; strh r1, [r0] ; adds r5, #2

**The rule.** The two cursors are one 8-byte local, `struct { u16 *top; u16 *bottom; } out;`, written `*out.top++ = v;`. An
8-byte aggregate that is never addressed lives in one DImode pseudo (a register pair, hence r4 and r5 side by side). Each
member read is `(set (reg) (subreg:SI (reg:DI) 0))`: in the cse dump of the exact source the copy is still there, and the
step works on the subreg. A pointer in a pseudo of its own gets no copy, or cse replaces it (either every use becomes the
pointer, or the step becomes `adds r4, r0, #2`).

The source change, and the measured result: the same C with the two pointers as separate locals 1715 -> 0 and 1865 -> 0
(standalone judge), both 0 in the app. The saved bests had been 470 and 780, full of fences; the 470 one was not the
same program, its first cursor stood still in one arm. `u16 *out[2];` gives the same bytes as the struct. decomp-repair
rule `thumb_two_output_cursors_as_one_record` (#7737).

Failed experiments that would otherwise be repeated: about 6,400 spellings with two separate pointers (`*p++`, a block-local
copy before or after the step, `static inline` helpers on `p` and on `&p`, a shared scratch pointer, single fences,
`volatile`), best 13 differing rows; a third member in the struct (12 bytes, so no register pair) 3762.

What is controlled evidence and what is one function: two functions of one game, and the cse dump. That a pair is
needed was tested only with these widths.
