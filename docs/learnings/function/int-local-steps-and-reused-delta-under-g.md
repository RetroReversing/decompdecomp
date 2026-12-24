---
title: int local steps and a reused float delta under -g
kind: function
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 593-instruction HUD marker drawer, `-G0 -mips3 -mgp32 -mfp32 -O2 -g`: two loops, each computing a squared distance
(`mul.s`, `c.lt.s`) and then calling a sprite drawer with coordinates truncated twice (`trunc.w.s; mfc1 $a2; mtc1 $a2;
cvt.s.w`).

The source change, and the measured result before and after (scores, the judge used):

A plain typed rewrite scored 1145 (the decompiler draft 14849), then, with the app's judge:

- `y = a; y = y - b;` on an `s32` local for `(s32) ((s32) (a) - b)`: 1145 to 585. The double truncation then goes
  through the argument register.
- `dx = ..; distSq = dx * dx; dx = ..; distSq += dx * dx;`, then `distSq *= K;` and the later dot product in `dx`
  too: 585 to 275 (each alone is worse or partial).
- `alpha = 2.75f - x; dx = dot; alpha /= 2.75f;` in place of one quotient: 245 to 0. The constant is then hoisted
  into a saved register before the loop.

Failed experiments that would otherwise be repeated:

A block-local `s32` for each truncation scored 605, no better than one function-wide pair.

What is controlled evidence and what is one function:

One function. Rules in decomp-repair (#5453) cover the staged truncation, the split squares and the moved divide.
