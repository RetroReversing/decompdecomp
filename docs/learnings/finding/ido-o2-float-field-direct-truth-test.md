---
title: IDO -O2 emits a different float compare order for a field used directly as a condition
kind: finding
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-26
---

A Quake N64 trigger-reset callback copies a nonzero float member to another
field, then sets two halfword state fields. The public QuakeWorld source
uses the float member directly as the condition in
[`multi_wait`](https://github.com/id-Software/Quake/blob/master/QW/progs/triggers.qc).

The machine draft scored 165 under the project's MIPS II profile. Under
the MIPS I profile above it scored 5, with one mismatch. The target's
`c.eq.s $f4, $f0` compared the zero register value first, while the draft's
`c.eq.s $f0, $f4` compared the loaded field first. The target and candidate
loaded the same values into those registers and used the same branch.

The draft first read the field into a float local, then tested the local
with `!= 0.0f`. Testing the field directly as a C condition scored 0 under
MIPS I. IDO reused the original load for the subsequent store. The app
rejudged and saved the exact source and profile. A separate local compile
using named record members for both the condition and the store also
scored 0.

Bare truthiness of the local, both written equality operand orders,
an early return, an empty equality arm, and an assignment inside the
condition all scored 5. Adding `-g3`, trying IDO 5.3, or using `-O3` also
left a score of 5 under MIPS I. IDO 7.1 `-O1` scored 1395.

This observation covers one function, with direct comparisons under the
same profile and a second exact source form. A repair that repeats the
field expression needs to establish that the read and its base are
nonvolatile and have no side effects.
