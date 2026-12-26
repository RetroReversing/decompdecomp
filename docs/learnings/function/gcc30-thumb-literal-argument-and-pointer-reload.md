---
title: gcc30 thumb literal call argument order, and a global pointer reread after a join
kind: function
compiler: gcc-3.0-gba -O2 -mthumb -mthumb-interwork
evidence: observation
date: 2026-12-26
---

A 56-instruction GBA polling loop (codebreaker-usa-unl sub_080025F8, -mcpu=arm7tdmi; camelot-gcc scores the same on
every step below). A record behind a global pointer, `G->x = f(G->x)` as the loop test.

The source change, and the measured result before and after (scores from the app's judge):

- `f(0xB, 0x08007E08, 0x27)` loads the address before `movs r0`; the target loads it last. A local
  `s32 n = 0x08007E08;` at the top of the function, or a `static inline` that only forwards three parameters: 60 -> 0.
- `(*(Obj **)ADDR)->a` for the reads after `if (G->x4C) G->x44 = 1;`, with `G` spelled `(Obj *)*(s32 *)ADDR` elsewhere:
  the reload lands at the join, 145 -> 60. Spelling every read one way keeps a copy across the join.
- `{ s32 y = p->x14 + 0x22; f(-2, y); }` for `f(-2, p->x14 + 0x22)`: 145 -> 85.

Rules (decomp-repair): thumb_pool_literal_second_argument_forwarded (#6365), thumb_negated_argument_staged_offset
(#6381), thumb_pointer_temp_read_as_word (#6386).

Failed experiments that would otherwise be repeated: passing the address as a symbol, a cast pointer, a string
literal, other parameter widths, or an inline forwarding only the address left the order unchanged (60).

What is controlled evidence and what is one function: one function.
