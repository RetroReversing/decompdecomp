---
title: agbcc sprite slot inline and dead parameter reuse
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-30
---

Twelve GBA functions of 47 to 90 instructions (`agbcc -mthumb-interwork -O2`) share two inlines: an entry lookup
(`id` in a record, a table behind a pointer at `+0x140` of a work-RAM global, 0x88 bytes each) and a "set sprite
slot" over a ROM table of `{s32 slot; s32 gfx;}` pairs. Saved bests were 2130 to 5935; all twelve are 0 (app judge).

The source shapes that made them exact:

- The `+0x140` pointer is a member, `((struct { u8 pad[0x140]; u8 *p; } *) SYM)->p`. `*(u8 **) (SYM + 0x140)`
  folds into one pool word (2775 -> 2275 on one of them). JSON rule `symbol_offset_pointer_member_read` (now ARM).
- The lookup is a `static inline` with a `u32` id returning `(Ent *) ((u8 *) base + (id - 1) * 0x88)`. Indexing
  `base[id - 1]` compiles `id * 136 - 136` (`subs #0x88`) instead of `subs #1` before the multiply (255 -> 0).
  An `int i = id - 1` local is worse (440).
- Entry fields are struct members (`ent->frame[i]`, `ent->slot[i]`), the table is `extern SlotDef D[];` read
  as `D[n].slot`, and the slot setter is a `static inline` whose body is also a standalone function of the game.
  Byte offsets like `[0x20]` in a draft were offsets, not `s32` indexes.
- A halfword the target loads into its own base register (`ldrh r3, [r3, #4]`), used as a call argument in the
  parameter's last use: `o = (Obj *) (u32) o->u4; f(((int) o) << 16, ...)` (10 -> 0). JSON rule
  `thumb_loaded_argument_through_dead_parameter`.
- Two such differences, `f((o->u4 - s->x) << 16)` twice: `d = s->x; d = o->u4 - d;` for the first and
  `d = s->y; o = (Obj *) (u32) o->u2; f(((int) o - d) << 16)` for the second (430 -> 0). Each alone is not exact.
- A trailing `if (!speed) speed = 1; slot->frames = speed;` was a `static inline` taking `s32 speed` (335 -> 0).
- One function needed `do {} while (0)` fences from `fence_solver.py` for a table/entry register swap (55 -> 0).
  That is scaffolding: no plain spelling was found.

Failed experiments: `u8`/`u16` locals or casts for the returned index, `-x + to`, `(to - from) * 0x10000`, and
passing the halfword through an inline parameter.

Controlled: the two rules on the C before the fix. The rest is one game's family.
