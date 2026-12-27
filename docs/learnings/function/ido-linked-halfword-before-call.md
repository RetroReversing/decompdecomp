---
title: IDO allocates a linked signed halfword differently when inlined into the store
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-27
---

Two menu callbacks load a signed halfword from an overlay symbol, add one,
and store the result to a halfword field immediately before another call.
The target puts that store in the call delay slot. The functions differ in
the source halfword, call arguments and callbacks, and a few flag masks.
Both were judged with IDO 5.3
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

With linked symbols and typed fields and prototypes, capturing the global
in a scalar local before the store scored 145 on each function. IDO put the
captured halfword in the call-result register and rotated temporary registers
in both branches. Using a separate narrow local or staging the address
before the callee tied 145 in the first callback. Writing
`state->selection = count + 1;` directly used the target registers for the
load and store and removed all 29 differences.

The app recorded byte identity for all 62 instructions of each function.
Their historical saved scores were 410 and 10. The earlier 10-point source
still used a numeric address for the halfword read. A transferred version
of that source scored 10 on the other callback as well.

The `signed_halfword_plus_one_into_member` rule performs the last change
from a typed checkpoint, using the relocation and target load, increment,
and delay-slot store as evidence. The typed checkpoint and complete match
also include manual symbol and callback declaration fixes.
The generated child separately judged 0 for each callback. Seven controls
with changed target or source evidence emitted no child.
