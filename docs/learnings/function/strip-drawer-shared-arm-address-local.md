---
title: Display-list strip drawer, one address local set in both arms
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

# Display-list strip drawer: one address local set in both arms, then `left > step`

A 560-instruction display-list strip drawer (a loop that loads a texture strip with `gDP*` words on a global `Gfx *`
cursor, then draws a plain or scissored texture rectangle). gcc-2.7.2-kmc, `-G0 -mips3 -mgp32 -mfp32 -O2 -g`; the
same source without `-g` scored 1060. Matched from a clean SDK-macro rewrite (app judge 0).

- The texture address `src + ((height - left) * width) / 2` is passed in both arms of `if (step < left)`. Held in one
  local assigned in each arm, it is computed into `$v0` and stored before the `slti` of the `MIN` clamp
  (1605 -> 480). Assigned in one arm only it changes nothing.
- The strip-height copy written first in its arm, before the macros, fills the clamp branch's delay slot
  (`move $a3,...`) (480 -> 220; alone 1605 -> 1655).
- The second arm's one-line load macro written as separate macro lines adds the target's `nop` before `mult`
  (220 -> 120; the `-g` line notes are part of the assembly).
- `if (step < (s16) height)` written as `if (left > step)` puts the two parameter copies before the table load
  (120 -> 0); library family `compare_sides_locals`.

Failed: statement orders of the three assignments before the test (120-750), and computing the table index first.
The evidence is one function.
