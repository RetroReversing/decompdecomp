---
title: IDO particle call needs a full vector buffer and a float zero argument
kind: finding
compiler: IDO 7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A Quake N64 particle helper scales its input direction into a local vector
and passes that vector onward. The scale function writes three floats,
and the particle function moves the last two argument registers into
floating-point registers. The public Quake source shows the same
operation in SpawnChunk.
[Official Quake source](https://github.com/id-Software/quake-rerelease-qc/blob/main/quakec/weapons.qc)

The machine draft gave the output buffer one word and declared the
particle call's zero argument as an integer. The existing
`ido_prototype_float_zero_register_argument` and `stack_object_extent`
composition scored 0 from 204 in the isolated judge. It widened the
buffer to twelve bytes and declared the zero argument as float, changing
the call's zero instruction to the target form.

On the same profile, the app independently matched typed C with a
three-float local array and float parameter types for the scale and the
last two particle arguments. The saved match has score 0. This is one
function and confirms the existing composition. No individual repair
score was measured.
