---
title: GBA two-axis clamp, m2c's 0xFFFFF900 bound makes the compare unsigned
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

old_agbcc -mthumb-interwork -O2, a 66-instruction GBA routine that takes a camera position from a packed record, scales
two offsets and clamps each to -0x700..0x700. m2c wrote the lower bound as `x < 0xFFFFF900`; the literal is unsigned,
so ours compared with `bhi` where the target has `bge`.

The source change, and the measured result before and after (scores, the judge used):

The app's judge. `x < (s32)0xFFFFF900` (or `< -0x700`): 1365 -> 130. Then updating the two parameters in place
(`arg0 -= dx; arg1 -= dy; arg0 >>= s; arg1 >>= s;`, both subtractions before both shifts): 120 -> 25. Then the byte
counter as `if (!(++*(u8 *)ADDR & 4))` in place of m2c's `tmp = *p + 1; *p = tmp; if (!(x = 4, x &= tmp))`: 0.
The first edit is decomp-repair's `signed_compare_high_literal` rule.

Failed experiments that would otherwise be repeated:

Reusing the parameters with the shift in the same statement as the subtraction left 12 register rows.

What is controlled evidence and what is one function:

One function.
