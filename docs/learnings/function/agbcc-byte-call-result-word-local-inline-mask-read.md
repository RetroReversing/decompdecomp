---
title: agbcc copies a byte call result before masking when it is a word local cast at each use
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

A 99-instruction GBA function calls a `u8` function, tests the result against 1 and then tests its bit in a flag byte.
The target keeps the result in `r2` and copies it after loading the flags (`ldrb r1, [r0]; adds r0, r2, #0; ands r0, r1`).
The draft's `u8 v; u8 flags; ... flags = p->flags; if (!(v & flags))` keeps it in `r1` and has no copy
(`ldrb r0, [r0]; ands r0, r1`), one instruction short.

The change: `s32 v;` with `((u8) v)` at each use, and the byte read written inside the test:
`if (!(((u8) v) & p->flags))`. App judge scores: the casts alone 135, the read inlined alone 135, both 135 -> 0.
Under `old_agbcc -mthumb-interwork -O2` all four spellings score 75, so the lower score there was no evidence of that compiler.
The matched function just before it in the game has the same spelling: look at the neighbour's C first.

Before the rule, no library family reached it (1510 proposals from the saved best, none better). Rule:
`thumb_byte_call_result_word_masks_inline_read` (decomp-repair PR 7854).
