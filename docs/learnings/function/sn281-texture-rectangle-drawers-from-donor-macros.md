---
title: texture-rectangle drawers written from the look-alike's packet macros (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281), -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-25
---

What the functions looked like: the sprite and image drawers of an N64 game whose earlier game was matched (texture rectangles with
clamped corners, strips of a texture, a sprite list), 100 to 700 instructions, saved bests of 5450 to 31565 under the project's
KMC GCC 2.7.2 profile. Tuning those bests led nowhere: they were scored under the wrong compiler and had no macros.

What matched them: the look-alike's typed source with its `WORDS` and `TEXRECT` macros, the globals mapped by lining up both
listings, each differing block read from the target, and the sn-n64-281 profile. Seven functions of 35 to 707 instructions were
exact at the first compile, and drawers with no look-alike were exact or within a few hundred when written from the same macros.

What the last rows needed, each measured with the project judge under that profile:
- register rows from an early `subu` of `a = 0xFF - p->alpha;`: two statements, `a = p->alpha; a = 0xFF - a;` (615 -> 0; one
  statement before, after or inline, `u8 a` and `a = 0xFF; a -= p->alpha;` gave 210 to 1645).
- a loop that draws copies side by side: the packet's six coordinates in locals before the loop, the two that step in the `for`
  header after the counter, `for (i = 0; i < 4; i++, xl += 0x240, xh += 0x240)` (6455 with them written in the macro, 234 with the
  steps at the end of the body, 24 in the header). When the target keeps `x` and shifts it in the loop, plain
  `(x + i * 0x90) << 2` in the macro instead (1977 with a stepped local, 0).
- `addiu $s2, $s3, 0x10; addiu $s3, $s2, -4` where ours folds the second to `+ 0xC`: `x += 0x10; x2 = x; x = x - 4;`, not
  `x2 = x + 0x10; x = x2 - 4;` (195 -> 0).
- `addiu $v1, $v0, -1` and `sb` of `0xFF` on one global: the step on a signed view, `switch ((*(s8 *)&G)--)`, with `G` a `u8`
  (900 -> 0; `(s8)G--` adds `0xFF`, and an `s8 G` stores -1).
- `lhu; sll 16; sra 16` before a stack argument's `sw`: the table element in an `s16` local first (670 -> 0).

- `if (T[0] == 0) { T[0] = 0x14; } else { T[0]--; }` where the target works the address out once before the test: one store of a
  `?:` (275 -> 0); and a member read as the subscript in every arm of a switch: one `s16` local before the switch (3430 -> 0).

The decomp-repair rules `constant_minuend_member_loaded_first`,
`signed_cast_of_byte_global_step_as_view`, `zero_wrap_or_decrement_store_ternary`, `switch_arms_shared_element_member_local` and
`tile_line_width_from_corners` (docs/learnings/finding/cancelled-term-in-width-macro-leaves-frame-words.md) make these edits, each
from its before to 0. The library already had the
argument local (`call_arg_load_hoist`), the two steps (`halfword_arithmetic`) and the header steps (`counted_for_cursor_step_to_header`).

What is controlled evidence and what is one function: each edit was scored alone from the same source, on one function each.
