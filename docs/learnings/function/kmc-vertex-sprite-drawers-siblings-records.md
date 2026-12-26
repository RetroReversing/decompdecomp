---
title: Two sprite drawers of 1140 and 1445 instructions from their siblings' records: a rotation in every arm, vertices through a stepped cursor, a stack-homed parameter read after the initialisers (KMC GCC 2.7.2 -O2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two neighbouring functions of an N64 game, saved bests m2c's drafts at 57618 and 113334. Each sets up the RDP, loads a
matrix, then draws every part of a sprite as four vertices and one texture load. Written once from the target, the function's
own profile unchanged. App's judge: the first 57618 -> 431 -> 0 (1803 at its first compile), the second 0 at its first submission (810
at its first compile).

Where the source came from: the per-frame routine just before them in the file (matched) has the actor record's tail, the packet
type and the vertex globals; two matched drawers elsewhere in the game have the `gDPLoadTextureBlock` parts (`CALC_DXT(w, 4)` for 32 bit,
`(w, 2)` for 16 bit; here also `(w, 1)`). The second function was then the first one's records and macros again.

What decided it, each figure the finished source with that one thing undone (standalone judge):

- **The rotation runs whole in each arm of the type test:** `if (t < 10) { step; rotate(); } else if (t == 10) { rotate(); } else if (t == 15) { step;
  rotate(); }`, not once after it under `t <= 10 || t == 15`: 1070. Cross-jumping leaves one copy; m2c shows a `goto` ladder.
- **Vertices go through a cursor stepped with its count:** `vp->ob[0] = ..; ..; vp++; COUNT++;` four times after `v = vp;`. `v[0]`..`v[3]` with one
  `vp += 4; COUNT += 4;`: 2365. The target stores the count four times (`addiu $v0, $a0, 0x1` to `0x4`).
- **A `sh $zero` for a vertex's z is a literal 0** in a corner record on the stack that is also set to 0: read from the record it is an `lhu` (887; 1230 in the
  second function). The second function's other quad does read its zero coordinate back: `sh $zero, 0x12($sp)`, then `lhu $v0, 0x12($sp)`.
- `yoff++` before `size += 1.0`: 1605 the other way round (the halfword store makes the compared float load again).
- `alpha - (0xFF - life)`: `alpha - 0xFF + life` and `life + (alpha - 0xFF)` 10, `alpha + life - 0xFF` 265. The fold moves the constant onto the other value.
- Four half sizes in the order `b.y, a.y, a.x, b.x`: 23 in x, y, z order. As chains (`a.x = b.y = -sz / 2;`) 421: the shift becomes `srl`.
- `size > max`, not `max < size`: 25.
- **Second function: the display-list cursor is read after the initialised locals** (`gfx = *arg0;` below `Vtx *v = NULL; ..`): 810 as `Packet *gfx =
  *arg0;` first. The parameter lives in the frame; after the initialisers it is loaded back from there (`sw $a0, K($sp); lw $t8, K($sp)`).
- The centre a getter fills through two addresses is `s16` (`lh`), though the getter's matched C says `u16 *`: 800 as `u16`, 400 with one of the two.

No difference in the bytes: `gDPSetTile`'s mask fields as `_SHIFTL(h == 32 ? 5 : 6, 14, 4)` or as whole words picked by `h == 32`; the early-return call with or without
its second argument, which is still in `$a1` (the callee reads it, so it is an argument); the clamp of the elapsed time as an `if` or a `?:`.

Library: `independent_statement_swap` (1605), `relational_operand_mirror` (25) and `store_run_order`, `same_line_store_reverse` (23) reach 0. New rules:
`constant_less_addend_grouped` (10 -> 0, decomp-repair #7477), `pointer_parameter_read_after_initialisers` (810 -> 0) and
`callee_filled_halfword_signed` (800 -> 0, both #7480). Turning the drafts into packets is left for a module: requests 1798320152-f775 and
1798326034-5f50.

The single-edit figures are controlled. The reasons given for them come from the instructions, not from the compiler's dumps.
