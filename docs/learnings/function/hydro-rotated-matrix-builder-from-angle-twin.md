---
title: a matrix builder taking its position as three floats is the angle builder with mat and inv exchanged
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

A 150-instruction leaf builds two 3x4 transforms from three angles (sine table) and a position passed as three `f32`
parameters. The saved m2c-style draft (flat offsets, initialised float locals) scored 6787 under `-O2` and 4782 with
only `-g` added.

Adapting the matched sibling that takes its position as a `const Vec3 *` was exact at the first compile: copy the three
float parameters into the sibling's `vx`/`vy`/`vz` locals, exchange the two transform members (position stored in the
first, rotation written to the second with the chained assignments), and judge under `-g`. Plain `-O2` scored 1560
(only the multiply nops missing).

One function: the match. Not tried: the same source without the three position locals.
