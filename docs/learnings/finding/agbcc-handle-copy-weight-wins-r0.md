---
title: old_agbcc gives a resolved handle r0 when its block-local copy outweighs the short temporaries
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

GBA functions that resolve a u16 handle after a call (`ldr r1, [r1]; cmp r0, #0; beq; ldrh r0, [r0]; adds r0, r0, r1`)
and then set several members through it in one long block. The target keeps the object in `r0` and its temporaries use
`r1` to `r3`. The draft has an extra `adds r3, r0, #0` (or `adds r7, r0, #0`) after the join and the temporaries take
`r0`. Fences around whole statements and `fence_solver.py` did not help.

The rule, from the compiler's source: `local-alloc.c` runs before `global.c`, so any one-block temporary takes `r0`
before a value that crosses the resolve's branch is looked at. The object therefore has to be a value of the block
after the join, and it has to be allocated first. `QTY_CMP_PRI` is `floor_log2(refs) * refs * size / length`, and each
reference counts its loop depth, so only the copy itself needs the weight. Two ways, by what the function returns:

1. A 340-instruction hit handler, 290 to 0 in the app. Give the object a dead starting value (`Obj *o = 0;`), resolve
   into a second variable and copy it inside nested one-shot loops:
   `t = resolve(h); do { do { ... o = t; ... } while (0); } while (0);`. Scores by depth: 0 to 2 gave 1020, 3 gave 1015,
   4 to 8 gave 995, 12 gave 10. Both parts are needed: without the starting value every depth gave 1025.
2. A 96-instruction child spawner, 661 to 0 in the app. The function returns the object, so `return child;` makes the
   copy into the hard `r0` that local-alloc serves first, again only with the starting value (`child = 0;`):
   `return child;` alone 1011, the starting value alone 681 to 691, both 376. The rest was the bit-field's declared
   unit: `u32 b3 : 1` where the draft had `u8 b3 : 1` stopped a mask of 1 from being shared with a later
   `flags & 1` (345 to 15).

Two leftovers met on the way:

- `adds r0, r0, r2` where the draft has `adds r0, r2, r0` for a `u16` parameter added to a shifted member: write
  `(p->x >> 8) - -dx` (15 to 0). Turning the operands round in the source changes nothing.
- Two spill slots swapped: the slots follow the numbers gcse gives its registers. Two never-true tests far away from
  the slots (`if ((u16)v & 0x10000) v = 0;` twice, one was not enough) changed the order (8 to 0). See also
  `agbcc-dead-stores-reorder-gcse-stack-slots.md`.

What is controlled evidence and what is one function:

Two exact functions. The priority formula is read from the compiler's source. The nested loops, the dead tests and the
double negation are scaffolding that makes the bytes come out, not a guess at the original source.
