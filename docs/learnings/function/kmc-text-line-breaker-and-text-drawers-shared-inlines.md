---
title: Three text functions share inlined neighbours: a line breaker and two drawers from the font's records
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three neighbouring text functions of one N64 game, each matched from the target with records for the font and its glyphs
(isolated judge, then the app: matched, 0):

| function | what it is | instructions | saved best | path |
|---|---|---|---|---|
| func_8006CCB8 | the height of a text wrapped at the margin | 188 | 10227 | 2430, 1340, 480, 220, 10, 0 |
| func_8006DB84 | one line of text drawn over a black box | 502 | 21730 | 415, 0 |
| func_8006CFA8 | a wrapped text drawn over a black box | 759 | 27845 | 2440, 825, 265, 110, 0 |

What they share are matched neighbours inlined: the text width (a loop over the string, `& 0xFFFF`), the box (four packets and
`gSPScisTextureRectangle`, `s16` coordinates clamped at 0) and the scan for the next word (`while` not `done`, a `switch` on 0, 9, 10,
13, 32, the width added through a `u16 *`). Copied in as `static inline` with their matched C, they gave the big functions
almost whole. The parameter types are part of it: the box's coordinates as `s32` give 6055 in func_8006DB84.

What decided the last rows:

- `y += font->ascent + font->descent + 1` with the sum made first: 860 -> 0 in func_8006CCB8. func_8006CFA8 has the plain statement in
  the same place. See the finding "kmc-272-constant-in-a-step-or-return-stays-in-its-own-sum".
- a glyph's address read in two arms (`glyphs + 32 - lo` for a space, `glyphs + c - lo` for a character) through one
  function-level pointer: 10 -> 0 (`subu $v0, $v1, $v0`, not `subu $v1, $v1, $v0`). `glyphs - lo + 32` keeps the 10 even with it.
- `str++` after the bounds test's block, not before it: 210. The nonzero return first (`if (total != 0) return y; return 0;`): 260.
- the texture's address read into a local before `gDPLoadTextureBlock_4b(gfx++, addr, ..)`: 415 -> 0 in func_8006DB84. Width and height
  in locals as well: 5295.
- the outer loop as `while (!done)`, not `do`/`while`: 110 -> 0 in func_8006CFA8.
- the second scissor of func_8006CFA8 subtracts the left margin where the first subtracts the right one. That looks like the game's own slip; copying
  it is 825 -> 265.

The library reaches 0 from m2c's untouched draft of func_8006CCB8 with the rules of decomp-repair #7119:
`m2c_text_line_breaker_word_loops` 1725, `compound_two_reads_and_constant_as_own_sum` 870, `byte_extern_halfword_loads_retyped` 270,
`success_return_past_else` 10, `m2c_arm_table_element_address_one_local` 0. The two drawers' drafts need their packets and
inlined callees recovered first (on the repair list).

Failed: `glyphs - lo + 32` with the shared pointer (10).
