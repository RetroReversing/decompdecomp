---
title: agbcc halfword field clear mask register
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-30
---

What the functions looked like: two GBA timers (24 and 36 instructions, `agbcc -mthumb-interwork -O2`) that clear six
bits of a halfword when a countdown ends. The target has the halfword in `r1` and the mask in `r0`, which takes the
result: `ldrh r1, [r2, #2]; ldr r0, =0xFFFFE07F; ands r0, r1; strh r0, [r2, #2]`.

The source change, either of: the field declared as a bit-field and assigned 0 (`u16 lo:7; u16 mid:6; u16 hi:3;`,
`p->mid = 0;`), or with the two locals kept, the mask taking the result (`flags = *at; mask = 0xFFFFE07F; mask &= flags;
*at = mask;`). Score 10 -> 0 both ways, both functions, the app's judge.

Failed: `*at = (u16) (mask & flags);` (10); `mask = ...; flags = *at; mask &= flags;` (60: the constant is loaded first).

Evidence: two functions of one game. The repair is decomp-repair's `thumb_halfword_field_clear_mask_first`.
