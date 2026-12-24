---
title: GBA RGB555 fade: read all three channels first, `s16` halfword, `s8` channels
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A GBA palette fade: `u16` counter `for (i = 0; i != 0x100; i++)`, each colour split with `lsls r1, r2, #16`,
`lsrs #26`, `lsrs #21` and an `ands` with a held `0x1F`, then a signed amount added to each channel and clamped to
0..31, and `strh`. 85 instructions.

The source change, and the measured result before and after (scores, the judge used):

The app's judge. m2c's draft (which also stepped `u16 *` by 2) scored 2160. The match reads the three channels first
(`r = ((u16) color >> 10) & 0x1F; g = ...; b = color & 0x1F;`), then `r += amount;` and the clamps for each. `color`
is `s16` with `(u16)` casts in the two shifts, which keeps `color << 16` in one register and both shifts unsigned
(1120 -> 80 from the typed loop). The last 80 (`g` and `b` in each other's registers) needed one
`do { if (b < 0) b = 0; } while (0);` (`fence_solver.py`): 0. From m2c's draft, decomp-repair's rule
`arm_rgb555_fade_extract_then_add` gives 450 and library families reach 0.

Failed experiments that would otherwise be repeated:

`u16 color` shifts the zero-extended value (`lsrs r0, r1, #10`); `s16 color` without casts gives `asrs` (680);
`volatile` on the source or the local does not help. Declaration orders of `r, g, b` do not move the registers (80).

What is controlled evidence and what is one function:

One function.
