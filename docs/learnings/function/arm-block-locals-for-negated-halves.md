---
title: arm block locals for negated halves
kind: function
compiler: gcc-2.7.2-kmc
evidence: observation
date: 2026-12-24
---

A 153-instruction quad initialiser (two arms of four vertex calls, float parameters `width` and `height`), KMC GCC
2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2 -g`.

In the arm that negates both halves, `height = -halfH;` and `width = -width;` became block locals: `f32 top = -halfH;`
and, around the last two calls, `{ f32 left = -width; ... }`. From 210 (float saved registers only) to 0 on the app's
judge. `top` alone scored 479 and `left` alone stayed at 210. Cause (explain_regs): local-alloc gives the two block
locals `$f20` and `$f22` first, so the function-wide zero local conflicts with both and takes `$f24`.

Also needed: `-g` (the `nop` after each `mfc1`), the zero held in a local set just before the branch, and the
parameter `width` copied to a local (`entry_parameter_copy`).

Not enough: `prove_chain` with the web-split and parameter-copy families and `--combine 8` stays at 210. Repair request
1798119320-fb0c.

One function; not a controlled experiment.
