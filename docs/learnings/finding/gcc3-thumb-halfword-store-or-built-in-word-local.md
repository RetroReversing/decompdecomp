---
title: GCC 3.0 Thumb narrows a difference ORed with a shift when it is stored to a halfword
kind: finding
compiler: GCC 3.0 Thumb -Os
evidence: verified
date: 2026-12-26
---

A screen-fade loop writing a blend register with `strh`, `gcc-3.0-gba -Os -mthumb -mthumb-interwork -mcpu=arm7tdmi`. The target
has `movs r3, #0xf; subs r2, r3, r4; lsls r3, r4, #8; orrs r2, r3`.

`*(vu16 *)R = (0xF - i) | (i << 8);` does the arithmetic in halfword mode and loads 15 from the pool (score 6565). A
block-local `u32` still misses (1060). One function-scope `u32 v` shared by the loops, `v = 0xF - i; v |= i << 8; R = v;`,
is exact (0). Repair: decomp-repair rule `thumb_halfword_store_or_built_in_word_local`.

One function (three loops); the rule was checked on it and on its machine draft (7855 to 850).
