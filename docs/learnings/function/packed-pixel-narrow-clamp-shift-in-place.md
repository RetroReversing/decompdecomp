---
title: Darkening a 5551 palette: s16 channels, clamps after all extractions, shifts in place before the OR
kind: function
compiler: SN64 GCC 2.8.1 (sn-n64-281), -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A function that rewrites every entry of 16-entry style palettes (5/5/5/1 pixels): red and green are lowered by 4 and
clamped at 0, blue and alpha are kept. SN64 GCC 2.8.1, -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64.
114 instructions, 1530 saved, 0 after these edits:

```c
u16 c = colors[j];                              /* colors is s16 *: lh for red, lhu into c */
s16 r = ((colors[j] & 0xF800) >> 11) - 4;
s16 g = (c & 0x7C0) >> 6;
s32 b = (c & 0x3E) >> 1;
if (r < 0) r = 0;
g -= 4;
if (g < 0) g = 0;
r <<= 11;
g <<= 6;
colors[j] = (c & 1) | (g | (r | b));
```

- The callee before the loop takes the function's first argument (its matched C reads it): 3006 -> 1910 with the table
  of pointers also held in a local set before that call.
- The outer loop tests at the top and jumps back: `while (1) { if (i >= count) break; ... }`, not a rotated `for`
  (1910 -> 835), and the palette is read by subscript `colors[j]` (690).
- With `s32` channels the best was 70, register rows only, over several thousand spellings: a clamp's copy of the
  value took `$a0` from the pixel. `s16` r and g: 45; `if` clamps: 35; the split shifts and `(c & 1) | (g | (r | b))`: 0.

Failed: `MAX`/inline clamps, clamps inside the OR, temporaries reused for both channels, `c &= 1`, other SN and KMC
compilers (2.7.2-0006 gave the same register rows), the repair library's families from the 70 and 35 candidates.

The library rule `packed_channels_narrow_shift_in_place` takes the 35 candidate to 0 and the 70 candidate to 25.
One function; the individual steps are not controlled experiments.
