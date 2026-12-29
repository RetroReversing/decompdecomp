---
title: Pause screen, 8918 -> 18: one record for all the game state, one-member table elements, shifts in halfword arguments; the frame is still 24 bytes short (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 394-instruction N64 routine (the function's own profile) that loads two fonts, copies the shown frame buffer to the other one,
draws a texture rectangle and three texts from a window record of four halfwords, and waits for a button. Not matched: the
saved source has every instruction and register, and only the frame differs (`addiu $sp, $sp, -0x58` against `-0x70`).

The source change, and the measured result before and after (scores, `fast_judge.py`):

| edit | score |
| --- | --- |
| the saved draft | 8918 |
| written once from the target with typed records and packet macros | 5093 |
| the window record made a member of the same record as the screen size and the player count (its members are then read with `lui; lh %lo` each time instead of through one held address) | 3113 |
| `x * 4` in the calls' `s16` arguments written `x << 2` (`lhu; sll 18; sra 16` in the target, `lh` before) | 2113 |
| the two frame buffer pointers as an array of one-member records (`lui $at; addu $at; lw $a0, %lo(T)($at)` at each read) | 18 |

Putting the frame buffer array into that one record as well is worse (9345): it shares the table's address and spills.

The frame that is left: three 8-byte slots nothing reads. Two come from the text box written by its edges, `(x + w) - x` and
`(y + h - 15) - y`: combine cancels the first term and its pseudo keeps a slot, as in `cancelled-term-in-width-macro-leaves-frame-words`.
A third cancelled term anywhere (`(x + w) - w`, `(y + h) - h`) gives the exact bytes, but no macro or reason was found for it, so it
was not submitted: that arithmetic would only be there for the frame.

Failed experiments that would otherwise be repeated (all leave the frame short): static inline helpers for loading a font, copying
the frame buffer, drawing the rectangle (by value and by pointer) and the texts; the box by edges with the title row included
(`(y + h + 5) - (y + 20)`); the footer and the rectangle placed from the box's own height. Not tried: a halving of a value known to
be even (`even-difference-halved-by-division-leaves-frame-slot-kmc`).

What is controlled evidence and what is one function: one function, each row scored on its own. The decomp-repair rules
`halfword_argument_scale_shift` (3113 -> 2113) and `indexed_store_element_record` (2113 -> 18) do the last two steps.

Solved later the same day (18 -> 0): the frame buffer pointers read through a static inline accessor of a plain table;
`kmc-table-pair-inline-accessor-leaves-frame-slots`.
