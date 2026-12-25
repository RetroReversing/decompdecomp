---
title: Two ARM-mode screen drawers under GCC 3.0, natural C and one shared fill local
kind: function
compiler: GCC 3.0 (gcc-3.0-gba) -O2 -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

Two ARM-mode functions of a GBA game whose Thumb code is GCC 3.0: a glyph drawer (101 instructions) and a pixel run
(42 instructions). Both were tuned for hours under agbcc_arm and GCC 2.96 (8605 and 6220 saved; 60 and 1365 with
contrived tests under 2.96). Drop `-mthumb` from the project's GCC 3.0 flags and start again from plain C: the first
typed compile was 1200 and 705. The signs of this compiler in ARM code: `push {r4-r8, sb, sl, lr}` with no `fp` frame,
`sub sp, sp, #4` moved below the first loads, and a long conditional group (`ldrne; ldrbne; ldrhne; orrne; strhne`).

Glyph drawer, 1200 -> 225 -> 165 -> 0 (isolated judge, then the app):
- the cursor computed before the row pointer, as the target's loads are ordered (`ldr lr, [r5, #0x404]` first): 225;
- `dst = screen; dst += y * 0x78 + (x >> 1);` for one assignment, so the loaded pointer and the cursor share `lr`: 165;
- `width = g->width;` after both pointers: 0 (220 alone, 0 together). `typed_member_slide` finds both last steps.

Pixel run, 705 -> 10 -> 0. The rows were registers: the count in `lr` for `r4`, the cursor in `r0` for `ip`, and
`ldrbne r2` for `ldrbne r0`. A block temporary would have taken `r2`; `r0` is where the fill halfword lives in the loop,
so the byte read at the odd left end is the fill's own local: `v = *(u8 *)d; *d = v | (c << 8);`. With that: 10 (an
operand order, `orrne r3, r3, r2`). The odd right end the same way, `v = *d & 0xFF00; *d = v | c;`, with `v` a `u16`: 0;
with `s16` it stays 10. decomp-repair rule `arm_pixel_run_fill_local_shared_at_ends`.

The general reading: a conditional temporary in an unexpected register that a later variable of the function holds was
that variable in the source. Failed: 96 spellings of the pointer, the byte read and the last merge (none below 705), and a
second local for the count at each place it could be set (655 at best).
