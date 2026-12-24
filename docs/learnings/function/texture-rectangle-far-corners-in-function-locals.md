---
title: texture rectangle far corners in function locals
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 246-instruction glyph drawer: a display list, two 4-bit CI texture tiles, and two loops that each draw one copy-mode
texture rectangle per glyph, all written with the SDK's macros and `gfx++` on a local cursor.

The source change, and the measured result (the app's judge): far corners written in the macro's arguments,
`(x + t->w - 1) << 2, (y + t->h - 1) << 2`, scored 1000 with register and order rows only. The same sums set in two
function locals before the call (`xh = x + t->w - 1; yh = y + t->h - 1;`) scored 0: the compiler adds both corners
before it shifts either. The first typed rewrite scored 1300; copy mode's `dsdx` of `4 << 10` was the other 300.

Failed experiments that would otherwise be repeated: the same two locals declared in a block around each call scored
220; `* 4` instead of `<< 2` changed nothing (1000).

One function. The rewrite is decomp-repair's rule `texture_rect_far_corner_locals`.
