---
title: agbcc: an add after a call in the wrong register is a callee declared s32 that returns s16
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-27
---

What the function (or case) looked like and the exact compiler and flags:

A GBA function (68 instructions, catz `sub_080308CC`, `agbcc -mthumb-interwork -O2`) that adds a call's result to each
of four halfword fields. The only rows left were registers: the target has `ldrh r1; adds r0, r0, r1; strh r0`, ours
`adds r1, r1, r0; strh r1`. The callee was declared `s32`; its matched C returns `s16`.

The source change, and the measured result before and after (scores, the judge used):

Declare the callee `s16`: 40 -> 0 (the app's judge) with nothing else changed, including the saved
`(s16)(f(3) + (u16)x)` spelling. `signatures.py` names the mismatch (`[return-type]`), and the library's
`matched_integer_prototype` family finds it in one `prove_chain` step.

Failed experiments that would otherwise be repeated:

With the callee left `s32`, `x += f(3)`, `x = f(3) + x`, `x = f(3) + (u16)x` and the cast dropped all stayed at 40.

What is controlled evidence and what is one function: one function.
