---
title: IDO keeps the byte-store copy through an unsigned halfword chain
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-26
---

An N64 state handler subtracts a step from an unsigned byte count and clamps it
at zero. It stores the result into a halfword through a pointer held across
calls, then writes the result back to the original byte field. The target
copied the result to a scratch register between the stores. The saved C stored
the counter twice and IDO omitted that copy.

Writing the stores as a chain gave 217 to 22. Casting the halfword pointer to
its corresponding unsigned type in the inner store gave 22 to 2. The counter
ranges from 0 through 250, so the halfword and byte stores retain their values.
Declaring the counter ahead of the halfword pointer moved its spill slot from
`0x24($sp)` to `0x20($sp)`, giving 2 to 0. An unsigned halfword field view also
scored 0 with that order. The app verified linked equality across 37 instructions
under the active profile.

Declaring the counter first without changing the initial two-store form scored
215. Global-address aliases and the declaration reorder scored 20 with the
signed chain. Standalone byte temporaries, direct readback and same-line
independent stores remained at 217. These controls isolate the chain's inner
type and the declaration order for this one function.
