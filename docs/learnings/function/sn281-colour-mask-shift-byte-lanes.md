---
title: sn281 colour mask shift byte lanes
kind: function
compiler: sn-n64-281
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

South Park: Chef's Luv Shack `func_80135698` (25 instructions, two display-list colour packets), `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The target builds 0xFFFFFF as `lui $v1, 0xff` plus one `ori` per use and keeps both `and`s.

The source change, and the measured result before and after (scores, the judge used):

`(c & 0xFFFFFF) << 8` written as `((c & 0xFF0000) << 8) | ((c & 0xFF00) << 8) | ((c & 0xFF) << 8)`: app judge 200 -> 0. decomp-repair rule `low_rgb_mask_shift_byte_lanes` (RetroReversing/decomp-repair#8168).

Failed experiments that would otherwise be repeated:

A single mask, inline, in a local, in a `const` local or through a `static inline` helper folds the `and` away (920). Both masks in locals at the top keeps them but shares one constant register (200). The lanes inside the mask only, `((c & 0xFF0000) | (c & 0xFF00) | (c & 0xFF)) << 8`, also scores 200: the shift has to be distributed.

What is controlled evidence and what is one function:

One function, one compiler. `sn-n64-272-0004` and `-0006` score the same 0.
