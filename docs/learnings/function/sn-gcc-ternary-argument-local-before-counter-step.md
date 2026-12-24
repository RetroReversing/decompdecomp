---
title: A choice argument held in a local set before the counter step (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 70-instruction N64 list-menu drawer: a title call, then a loop over the menu's items with an `s16` index
and an `s16` line position, one draw call per item with a colour chosen by whether the item is selected.
The profile recorded for it was KMC GCC 2.7.2; it matched only under SN GCC 2.8.1 with the flags above.
The target makes the choice before stepping the position: `bne; move $a1, $zero; addiu $a1, $zero, 5;
addiu $v0, $s2, 0xe`.

The source change, and the measured result before and after (scores, the judge used):

- `for (i = 0; i < m->count; i++)` to `i = 0; while (1) { if (i >= m->count) break; ...; i++; }`: the test
  stays at the top of the loop (3090 to 860; decomp-repair `loop_else_break` already does this).
- `y += 14; draw(p, (i == m->selected) ? 5 : 0, ...);` to `color = (i == m->selected) ? 5 : 0; y += 14;
  draw(p, color, ...);`: 860 to 0 (decomp-repair rule `ternary_argument_local_before_step`).

Failed experiments that would otherwise be repeated:

- `while (i < m->count)` and the `for` loop, with the colour in a local: 2415.
- The local in a block after the step: 515.
- The `?:` turned into an `if` after `color = 0`: exact only with the `while (1)` loop, not needed.

What is controlled evidence and what is one function:

The scores are the app's judge on this one function.
