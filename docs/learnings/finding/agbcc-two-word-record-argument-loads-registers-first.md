---
title: agbcc two word record argument loads registers first
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-30
---

What the function looked like: a GBA wrapper, `agbcc -mthumb-interwork -O2`, that passes two neighbouring word members,
a third, its own `s16` parameter and a zero. The target loads the two words into saved registers (`ldr r4, [r0, #8];
ldr r5, [r0, #0xc]`) and moves them to the argument registers last and in the order `adds r1, r5, #0; adds r0, r4, #0`.

The source change: the callee takes the two words as one record passed by value (`f(obj->pos, obj->z, n, 0)` with
`typedef struct { s32 x, y; } V;` and `s16 f(V, s32, s16, s32);`). Score 10 -> 0 on the app's judge.

Failed: the two members read into locals first, three locals, and a local copy of the record all stay at 10
(`adds r0, r4` comes before `adds r1, r5`).

Evidence: one function.
