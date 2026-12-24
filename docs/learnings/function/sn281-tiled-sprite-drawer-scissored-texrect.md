---
title: a flippable tiled sprite drawer as SDK load-tile and scissored texture-rectangle macros, with both edge increments after both conversions (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 586-instruction N64 sprite drawer: two tile loops that count by a direction of 1 or -1 (the flip flags), a
`switch` on the image format with one texture-tile load each (CI4, CI8, RGBA16, RGBA32), then either a plain or a
scissored texture rectangle. The saved best was an m2c draft of raw packet stores (41858) under the project's
`-mfp64` profile; the target uses even float registers only, and it is exact under `-mfp32`.

The source change, and the measured result before and after (scores, the judge used):

The exact judge, isolated. A typed rewrite with gbi.h's own macros (`gDPLoadTextureTile_4b`, `gDPLoadTextureTile`,
`gSPTextureRectangle`, `gSPScisTextureRectangle`) and the cursor as the parameter scored 2560 at its first compile
(3288 under `-mfp64`). Then:
- `d = h - v; if (d < 0) d = -d;` as `d = abs(h - v);` (`bgez; move; negu`): 1810. An `ABS` ternary of the
  difference gives `subu` twice instead (3246). The library's `abs_idiom` does this.
- `t = v;` at the end of both direction arms, not after the `if`: 1065. The library's `join_store_into_leaves`.
- `x1 = (s32) (a) + 1; y1 = (s32) (b) + 1;` as `x1 = (s32) (a); y1 = (s32) (b); x1++; y1++;`: 0.
  decomp-repair `converted_pair_offset_deferred`, extended to an added constant.

Failed experiments that would otherwise be repeated:

Splitting only one of the two sums (420, 460) or incrementing each right after its own conversion (620).

What is controlled evidence and what is one function:

One function; the app recorded the exact source and the per-function profile.
