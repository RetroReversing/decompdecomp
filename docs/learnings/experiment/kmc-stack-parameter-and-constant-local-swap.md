---
title: KMC GCC: a stack parameter and a constant local with their registers exchanged, what did not move them
kind: experiment
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

What it looked like: an N64 menu function (295 instructions, Top Gear Rally 2, still open at 25) that works two hues out
with an inline float to unsigned conversion (`c.le.s`, `trunc.w.s`), `(row - top) * (255.0f / (bottom - top)) + time`.
All that differs is that the target holds the stack parameter `time` in `$a3` and `row` (150) in `$a2`, and the draft
the other way round.

Why the draft does it: global allocates by floor_log2(refs) * refs / live length. The .lreg dump gives `time` 3
references over 96 and `row` 2 over 70, so `time` goes first and takes `$a2`. The target needs `row` first.

Measured with fast_judge, none better than 25: all six orders of the three constants' initialisers, at three places;
the hue in an inline helper with `s32`, `u8`, `s16` and `u16` parameters and `u32` or `u8` results; the hue locals as
`u8`, `u16` and `u32`; the colours as six bytes, `u8[2][3]` and a struct; one-shot `do { } while (0)` around the
constants, the stores or either hue; `row` as `top + 20` and as `bottom - 15`; 1,376 children of the library's families.

What did help on the way: hue locals declared `u8` (the byte is taken from the conversion's register in the next block),
from 655 to 50, and clearing four bits of a flags word as `flags &= 0xFFF0FFFF` instead of a bit-field store, 50 to 25.
