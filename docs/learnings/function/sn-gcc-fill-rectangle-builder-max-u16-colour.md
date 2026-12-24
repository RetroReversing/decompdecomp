---
title: SN GCC 2.8.1 fill-rectangle builder: MAX(x, 0) clamps, lane byte swap, u16 fill colour
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

A 290-instruction display-list builder of an N64 game drawing a filled rectangle in primitive or fill mode,
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The machine draft stood at 12360. A plain typed
rewrite in SDK-style packet blocks (`{ Gfx *_g = gfx++; _g->w0 = ..; _g->w1 = ..; }`) began at 7580 and reached 0.

The source changes, measured with the app's judge (each score is with the earlier ones applied):

- the tested field `(flags >> 28) & 3` held in a local declared before the flag test: 7580 -> 7020 (on the final
  source, writing it in the inner `if` again gives 435);
- the scissored rectangle's clamps as the SDK's `MAX(x, 0)`, `x > 0 ? x : 0`: 7020 -> 2920 (on the final source,
  `x < 0 ? 0 : x` gives 3590: it distributes the mask and shift into both arms, the MAX form gives
  `bgez; move reg, $zero`);
- the colour computed before the first packet of its arm: 2920 -> 830;
- the byte-swapped colour with `((c >> 16) & 0xFF) << 8` for the third lane, not `(c >> 8) & 0xFF00`: 830 -> 395
  (the target shifts by 8 once only for each lane);
- `r` and `(g << 8) | ALPHA` in two block locals, `r | g | (b << 16)`: 395 -> 205;
- the RGBA5551 fill colour declared `u16`, not `u32`: 205 -> 0.

Controlled evidence: the casts of the SDK's `_SHIFTL` (`(u32)` inside or outside the mask) made no difference.
The rest is one function. decomp-repair's JSON rules `max_zero_greater_spelling`,
`byte_swap_third_lane_mask_shift`, `fill_colour_halfword_local`, `assignment_above_packet_block` and
`tested_shift_field_local` make these steps (`or_constant_lead` already made the colour locals).
