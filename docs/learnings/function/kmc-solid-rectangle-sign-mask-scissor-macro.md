---
title: Sign masks on every corner of a rectangle packet are gSPScisTextureRectangle under KMC GCC 2.7.2
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An N64 drawer of one solid rectangle (132 instructions, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`): it loads the
display-list cursor from the caller's pointer, writes four fixed commands, then the words `0xE4`, `0xB4` and `0xB3`, and
stores the cursor back. Each corner is `sll 18; sra 16; nor; sra 31; and; andi 0xFFC`, and the `0xB4` word has two
`slti rX, rY, 1; negu; and; negu` corrections. m2c writes `(v * 4) & ((s32) ~(s16) (v * 4) >> 0x1F) & 0xFFC` and
`-(t & -(t < 1))`.

Those are the SDK macro's `MAX((s16) (v), 0)` and `MIN(.., 0)`, which this compiler makes without a branch (IDO keeps the
`if`s). Written from the target with `gSPScisTextureRectangle(gfx++, x0 << 2, y0 << 2, x1 << 2, y1 << 2, 0, 0, 0, 0x400,
0x400)`, `x0` and `y0` clamped to zero in the parameters before it and one `Gfx *_g = gfx++;` block a command, it was
exact at the first compile: 9865 -> 0 (`fast_judge.py`, then the app's `compile_and_diff`).

From m2c's draft the decomp-repair rule `m2c_sign_mask_texture_rectangle_loaded_cursor` (#7086) does it in one child, 11190 -> 0.

What does not work: the cursor as a `void *` stepped through `(*(Gfx **) &cursor)++` lives on the stack (7500); a word
pointer copied before a byte step, `p = (s32 *) c; c = (u8 *) c + 8;`, 2375. What changes nothing: the clamps as `if`,
as a ternary or as m2c's mask, and `s16` or `s32` for the two far corners.

The spelling comparisons are controlled (one edit each on the exact source); the shape is from one function.
