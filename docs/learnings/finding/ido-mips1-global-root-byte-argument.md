---
title: A call argument derived from a global root needs a byte-pointer offset
kind: finding
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A Quake N64 entity transition passes the address of a position
member to a helper. The target loads the entity pointer from the
first word of a global root and adds the byte offset in the
call's delay slot. The saved draft had the right literal offset
but added it to an inferred word pointer.

The draft scored 1075 under MIPS II and 150 under MIPS I. Casting
the loaded root pointer to a byte pointer before adding the
literal scored 0 under MIPS I. The app independently verified
and saved the exact source and per-function profile.

The existing [byte-offset rule was extended](https://github.com/RetroReversing/decomp-repair/pull/8198)
to recognize an address-of-global root with member offset zero.
The new site requires the same callee and exact displacement in
the target delay slot. It emitted the verified C, and a source
whose offset disagreed with the target produced no candidate.
This measures one function with no additional scaffolding.
