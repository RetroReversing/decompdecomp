---
title: a grid of boxes drawn in two frames: a held factor and a stepped product give GCC 3.0's muls under GCC 2.96
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 146-instruction Thumb function (and its copy
0x80000 further on) that clears a screen and then, for two frames, draws 4 rows of 7 boxes with three calls each through
RAM function pointers (`ldr r6, =0x030006F4; bl _call_via_r6`). Kept at 9100 with m2c's calls to the `_call_via_rN` stubs. The
game is GCC 3.0 code judged under 2.96 (gba-gcc-296-near-misses-are-gcc-30.md).

The source change, and the measured result before and after (the isolated judge; the app recorded 0 for both functions):

- The callees are RAM functions declared `__attribute__((long_call))`, not the stubs, and the screen is
  `G->screens[G->cur]`. That typed C, with plain `for` loops and `col * 0x19 + 0x24`, `+ 0x25` and `+ 0x26` in the calls, is
  exact under a scratch GCC 3.0 `-O2`. Under 2.96 it is 6650.
- The target multiplies in the loop (`movs r3, #0x19; adds r4, r7, #0; muls r4, r3`) and steps the product for the last
  call (`adds r4, #0x26`). 2.96 needs both written out:

```c
step = 0x19;
x = col * step;
f(screen, x + 0x24, y, 0x11, 0x11, 0xF);
f(screen, x + 0x25, y + 1, 0xF, 0xF, 6);
x += 0x26;
g(screen, x, y + 2, 0xD, 0xD, color++);
```

| C under 2.96 | score |
| --- | --- |
| three plain sums | 6650 |
| `-fno-strength-reduce` with the plain sums | 2840 |
| the held factor alone | 2200 |
| the stepped product alone (`x = col * 0x19`) | 7164 |
| both | 0 |

With a literal factor 2.96 reduces the loop's product or, with `-fno-strength-reduce`, writes shifts and adds. With the
factor in a local set in the loop it keeps `muls`, and no extra flag is needed.

Failed experiments that would otherwise be repeated: with the held factor, `x + 0x26` inline and `color++` as a statement of
its own is 930; `-fno-gcse` made the plain sums worse (5819).

The rewrite is decomp-repair's rule `thumb_product_sums_step_local_running` (6650 -> 0 in one child).
