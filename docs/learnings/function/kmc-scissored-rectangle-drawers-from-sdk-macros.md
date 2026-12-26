---
title: Text and image strip drawers written from the SDK's block load and scissored rectangle macros
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three N64 display-list drawers on a global cursor, stuck at 20,000 to 23,000 after long searches from m2c's draft: an
828-instruction text drawer and two 624 and 627-instruction image drawers that load a texture in strips. Signs in the
target: a corner clamp without a branch (`sll 2; sll 18; sra 16; nor; sra 31; and; andi 0xffc`), S and T corrected with
`slti $v, 1; negu; and`, and a 0xF3 word clamped with `slti 0x800; beql; addiu 0x7FF`.

The source change, and the app judge's scores:

- Each function was written once from the target: records for the image, glyph and font, and each packet as
  `{ Gfx *_g = gDispListCursor++; _g->w0 = A; _g->w1 = B; }`. The rectangle is the SDK's `gSPScisTextureRectangle`: `MAX((s16) x, 0)`
  is the branchless clamp, and the top corner's sign test has no `(s16)`, which is why it reads `sll 2; bgez`.
- Text drawer: 24475 at the first compile, 190 with the image record's fields and the `MIN` right, then 0. Image drawer: 5, then 0.
  Its twin: 0 at the first compile from the matched C, with the colour as four `u8` parameters.
- Last steps of the text drawer, each undone alone in the match: the space test as an arm of its own
  (`if (c == ' ') { S } else if (!done[i]) { .. } else { S }`, else 75), one `u8` local for the character of both loops (else 85),
  and `c = text[j]; c -= first;` in two statements (else 90).
- Last step of the image drawer: `(top + y + height) << 2` for `(y + top + height) << 2` (5 -> 0). Exchanging the two-term
  edge `(y + top) << 2` instead changes nothing.
- The strip's row offset is `u32`, so the macro's test of the top corner for a negative value folds away.

Failed experiments that would otherwise be repeated:

- The 0xF3 word's limit as `lrs > 0x7FF ? 0x7FF : lrs` in place of `MIN(lrs, 0x7FF)` in the matched text drawer: 21790.
- The strip's row offset as `s32` in the matched image drawer: 6548.
- Writing only the rectangles of m2c's untouched draft as the macro: 48363 -> 53818. The draft is wrong elsewhere too.

Controlled: decomp-repair rule `m2c_clipped_texture_rectangle_global_cursor` takes the matched text drawer with only its two
rectangles in m2c's form from 12514 to 1507 (the rest is m2c's casts). `minus_step` and `disjoint_local_merge` recover the text
drawer's last steps, and rule `shifted_three_term_sum_first_pair_swap` the image drawer's. Everything else is these three functions.
