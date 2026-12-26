---
title: GCC 3.0 Thumb: two separate bound tests around an arm are a switch default, and `extern T *D_...` for the pointer
kind: finding
compiler: gcc-3.0-gba -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-26
---

A 48-instruction GBA command check tests `cmp r3, #6; bhi arm; cmp r3, #3; bcs exit`. `if (v > 6 || v < 3)` is folded
into one biased test (`subs; cmp; bls`). `switch (v) { case 3: case 4: case 5: case 6: break; default: arm }` keeps both
(1020 -> 210; `case 3 ... 6:` the same). The last row: the pointer global read as `*(struct S **)0x03000134` loads its
address before a call, the target after it; `extern struct S *D_03000134;` is exact (210 -> 0, app judge).

Failed: two `goto`s or nested `if`s (560 from the same typed C), a volatile read (820), a volatile pointer read or a
`do { } while (0)` for the last row (210).

One function. Rules: decomp-repair `arm_outside_range_or_as_switch_default`,
`thumb_constant_address_casts_as_externs` (extended to pointer globals).
