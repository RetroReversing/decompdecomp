---
title: agbcc: RGB555 channels extracted first, then stepped, in s16 locals
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

What the function (or case) looked like and the exact compiler and flags: a GBA palette row (90 instructions,
`agbcc -mthumb-interwork -O2`) adds a brightness to the three channels of eight colours and clamps each to 0..0x1F. The
target loads 0x1F before it applies the other two masks (`ldrh r2, [r7]; movs r3, #0x1f; adds r0, r2, #0; mov r1, sb;
ands r0, r1; ...; ands r2, r3; adds r2, r2, r5`). The saved best had 13 register rows and that `movs` lower down.

The source change, and the measured result before and after (scores, the judge used): extract all three channels, then
add, with every channel an `s16` local: `r = c & 0x1F; g = (c & 0x3E0) >> 5; b = (c & 0x7C00) >> 10; r += d; g += d;
b += d;`. In the app's judge worker the staged best (`g = c & M; b = c & N; t = (c & 0x1F) + d; r = t;
g = (g >> 5) + d; b = (b >> 0xA) + d;`, `b` a `u16`) went 265 -> 0, and a plain typed rewrite with one expression per
channel, `g = ((c & 0x3E0) >> 5) + d;`, 1405 -> 0. The app records the match. Decomp-repair rule
`thumb_rgb555_channels_extracted_then_added` (PR 7875).

Failed experiments that would otherwise be repeated: the statement order without the `s16` type (345), the masks written
as literals in the staged form (855), reading only the first channel early (25; with the third channel `s16`, 165), and
the loaded colour in an `s32` local instead of a `u16` (1755 to 2615 in three statement orders). The first two edits are worse alone, so no greedy search takes them.

What is controlled evidence and what is one function: one function, four starting sources. `old_agbcc` gives the same
code. The reason inside the compiler was not traced.
