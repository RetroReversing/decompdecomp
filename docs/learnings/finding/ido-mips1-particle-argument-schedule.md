---
title: IDO MIPS I can change a stack argument address’s position around a float multiply
kind: finding
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A Quake N64 particle helper scales a direction into a three-float
buffer and uses a float multiplication for the particle amount.
The official SpawnBlood source has the same shape, with a different
particle color.
[Official Quake source](https://github.com/id-Software/quake-rerelease-qc/blob/main/quakec/weapons.qc)

The machine draft scored 420. Combining `stack_object_extent` and
`ido_float_mul_two_int` scored 60 under MIPS II. Typed C with the
correct float arguments and a three-float buffer also scored 60.
The only mismatch was that the target computed the second call's
stack-buffer address after `mul.s`. Both candidates did it before
the multiply.

Staging the product in a local on either side of the first call
scored 60, commuting the multiply scored 70, and adding `-g3` scored
380. IDO 5.3 MIPS II scored 60 with the typed C. With IDO 7.1,
changing only `-mips2` to `-mips1` scored 0 for the saved typed C.
The app rejudged and saved the exact profile and source.

The paired profile trials establish the scheduling difference for
this function. Both versions contain the same instructions, so
this case has no load-delay nop that singles out MIPS I.
