---
title: sn281 reverb domodfunc self ternary and literals
kind: function
compiler: SN GCC 2.8.1 -O2
evidence: observation
date: 2026-12-29
---

South Park: Chef's Luv Shack func_8011B2D0 (36 instructions) is libultra reverb.c `_doModFunc`, SN GCC 2.8.1
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`.

`d->rsval = (d->rsval > 2.0) ? d->rsval - 4.0 : d->rsval;` through a pointer to the field, with the double constants
as literals (ROM .rdata 2.0, 4.0, 1.0), scored 0. The `if`/`else` with a second local and `*(f64 *) ADDR` loads scored
60; literals alone 720; the self ternary alone 120 (rule `float_wrap_store_then_self_ternary`, decomp-repair #8177).
`-mfp64` gave 85 and KMC 2.7.2 `-O2` 980.

One function: not a controlled experiment.
