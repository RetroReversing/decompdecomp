---
title: a numerator term named before the clamped divisor copy (KMC GCC 2.7.2 -g)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

An N64 camera-mode switch scales a 2D vector by `(len + (25.0f - len) * 0.05f) / d`, where `d` is `len` clamped
to at least 1.0f. The target loads 25.0f and copies `len` before the clamp, with the multiply in the compare
branch's delay slot.

`step = (25.0f - len) * 0.05f; d = len; if (d < 1.0f) { d = 1.0f; } f(v, (len + step) / d);` is byte-identical.

Measured, on the whole function (app judge scores):

- the whole expression written after the clamp: 1025
- `d = len;` before `step = ...`: 210
- the whole sum held in a local: 470 or 720, by where it stands
- a ternary divisor: 565

Repair: decomp-repair's `float_numerator_term_before_clamp_copy` rule. One function.
