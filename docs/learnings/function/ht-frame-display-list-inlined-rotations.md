---
title: Frame display list with two inlined plane rotations
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 603-instruction N64 frame setup: two plane rotations of a camera offset, a display list written packet by
packet, four `guPerspective` calls. Profile gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2 -g` (without `-g`: 3460).

The source change, and the measured result before and after (scores, the judge used):

From the m2c draft (27012) by a typed rewrite, judged by the app:
- the first `guPerspective` written whole in each of its three arms, not two locals set and one call: the target
  loads the fov and aspect in every arm (10195 -> 5510);
- the rotated value stored back into its axis between the two rotations (`y = t0;` before the second one), so the
  other axis, initialised from the same zero, keeps a register copy of its own (4675 -> 3770);
- the matrix index's increment as its own statement after the packet that follows the use (670 -> 300);
- three product pairs on one source line each, `t = f(a) * y; t += z * g(a);` (300 -> 0): under `-g` the assembler
  puts a `nop` before a `mul` that follows a line label (decomp-repair rule `debug_product_accumulate_line_join`).

Failed experiments that would otherwise be repeated:

`x = y = 0.0f`, initialiser order and chains through the camera-angle globals all compile alike. Writing a whole
accumulation as one expression moves the first product after the second call.

What is controlled evidence and what is one function:

One function.
