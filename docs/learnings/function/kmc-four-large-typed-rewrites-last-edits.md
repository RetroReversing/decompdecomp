---
title: Four N64 functions of 469 to 555 instructions written once from the target, and the last edit each needed (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Four functions of one racing game under its own profile, with saved bests of 16569 to 53118 (m2c drafts and one hand draft). Each
was written once from the target with typed records, then read against the diff.

The source change, and the measured result before and after (scores, `fast_judge.py`, then the app):

| function | first compile | the edits | score |
| --- | --- | --- | --- |
| a car's look-at matrices (469) | 12709 | `sins((s32) (deg * 182.04445f))`: a float passed straight to a `u16` parameter goes through the unsigned conversion | 1491 |
| | | the default vector's arm last (`if (!(opt) && !(x == 0 && ..)) { .. } else { 0, 1, 0 }`) | 0 |
| the game's default settings (501) | 960 | in the five menu entries, the colour stored before the second byte | 0 |
| an image drawn from two textures (540) | 1225 | both counts read before the two header walks; the row steps before the pixel steps, with `width << 1` | 110 |
| | | the row counter zeroed before the record's members are read | 0 |
| a window cut out of a wrapping texture (555) | 4205 | round-up as an `if`/`else`, not a ternary | 1230 |
| | | `w + (8 - (w & 7))` for `w + 8 - (w & 7)`; the 16-bit element's address as `idx * 2 + (u32) src` | 0 |

What each target showed:

- `lui $a0, D; ..; addiu $s0, $s0, -0x22D4` from one global to another: both are members of one record. All the settings are one
  record at the first global's address, with a player array in it; the copies (`lw` x4, `sw` x4 to an end address) are record assignments.
  Two saved registers both set to 0 and stored side by side in a loop are one `u64` member.
- `bgez; cvt.d.w; ldc1; add.d; cvt.s.d` is a `u32` converted to `f32`; the double is the compiler's own 4294967296.0 (checked
  in the ROM), not a global.
- An SDK texture load written with the macros' masks (`gDPLoadTextureTile`, its 4-bit form, `gSPTextureRectangle`) on the global
  cursor was right at the first compile.
- `v = v & -(v <= limit)` (`sltu; xori 1; negu; and`) is `if (v > limit) { v = 0; }`.

Failed experiments that would otherwise be repeated:

- `rows * (width * 2)` is regrouped as `(rows * 2) * width`; `width << 1` is not (40 for the difference;
  decomp-repair `halfword_member_scale_shift` does it).
- `stride = w + 8; stride -= w & 7;` 645; casts to `s32` in the round-up 1200 and 1230.

What is controlled evidence and what is one function:

Each row is one function. decomp-repair rules `round_up_remainder_taken_from_multiple` (1200 -> 0) and
`halfword_element_address_index_first` (30 -> 0) make the last function's two edits.
