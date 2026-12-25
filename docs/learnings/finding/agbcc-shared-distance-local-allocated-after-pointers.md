---
title: Two absolute differences through one distance local put the record pointers in r2 and r3 (agbcc)
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-25
---

A circle overlap test takes `|dx|` and `|dy|` of two records and compares `dx * dx + dy * dy` with the squared radius
sum. The target keeps the records in r3 and r2 and the second distance in r4; with a `u16` local for each distance
ours has the second record in r4 and the distance in r2 (360 by the app's judge).

The source set one local both times and copied the first value away: `d = t; dx = d; .. d = t;` (15). Staging the radius
sum, `t = a->r + b->r; r = t;`, gave 0. In the register dumps (`-da`) the second distance used once is local to
the last block, so local allocation takes r2 for it before the pointers are placed; set in two blocks it is a global
register, and the pointers come first.

Tried without effect: the `abs()` builtin (375), `if (t < 0) d = -t; else d = t;` (355 to 360), `do { } while (0)` around
either half, the sum's operands swapped.

One function. decomp-repair rule `thumb_shared_abs_distance_local` (#5593) makes the first step.

A related parameter shape, on its neighbour: two `u32` parameters read only by halves, copied `adds r5, r1; adds r4, r0`
in the prologue, are one record of four halfwords passed by value (10 -> 0; two records of two halfwords stay at 10).
