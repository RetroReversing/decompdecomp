---
title: Two 532-instruction GBA drafts in the tens of thousands are exact at the first compile once typed; a held member or record pointer undoes it (agbcc)
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Two GBA (Thumb) game functions of 532 instructions, agbcc `-mthumb-interwork -O2` (also exact with
`-fprologue-bugfix`; old_agbcc scores 850 and 5210): a boss-hit handler (three nested loops, saved best 26516) and a
platform mover (a loop over a `switch` of four cases, saved best 31540). Both bests were hand drafts in raw offsets,
`goto` loops, literal addresses and cached pointers.

The source change, and the measured result before and after (scores, the judge used):

Each was written once from the listing with the records of matched neighbours that use the same globals, `for` loops
with `break`, a real `switch`, and one member update per statement: 0 at the first compile, confirmed by the app.

Undoing one thing at a time in the finished platform mover (fast_judge) says which spellings carry it:

- a record pointer held across the loop body (`it = &items[i]; .. it->x`) in place of `items[i].x`: 41190. The library
  family `indexed_element_pointer_inline` undoes it (0).
- the step read once per block (`s32 d = items[i].dx; a->x += d; b->x += d; o.x += d << 5;`): 14625. Each store may
  change the member, so the target loads it again (`ldr r1, [r3]` before each `adds; str`). decomp-repair #7902, rules
  `thumb_held_step_reread_each_update` and `thumb_shared_step_local_reread_each_update` (0).
- a two-bit field's flip `f ^= 1` as masks, `p[0] = (p[0] & ~0xC) | ((1 ^ ((u32)(p[0] << 0x1C) >> 0x1E)) << 2);`: 9340.
  decomp-repair #7902 extends `thumb_byte_field_flip_bitfield` to the byte read in place (0). As a cast record it needs
  a long tail: `struct { u8 lo:2; u8 f:2; }` alone gives 3395, with `u8 tail[16];` after it 0.
- no difference: `f = 1 ^ f` for `f ^= 1`, or keeping an unused call result in a local.

Failed experiments that would otherwise be repeated:

On the untyped saved draft the same steps hardly show: the reread steps 31540 -> 30965, the field flips alone 33700
(worse). A draft this far off is not tuned step by step; type it first.

What is controlled evidence and what is one function:

The undone spellings are controlled (one change each from an exact source) but on one function; the typed rewrite is two
functions of one game.
