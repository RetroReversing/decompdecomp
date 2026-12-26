---
title: IDO MIPS I callback dispatch reads through a staged halfword address
kind: function
compiler: IDO 7.1 -O2 -mips1
evidence: verified
date: 2026-12-26
---

A call-free dispatcher reads a signed state field and chooses a callback.
The target computes the field's address with `addiu` and reads it with a
zero-displacement `lh`. The compiler can fold the address into the load when
the source reads the field directly.

The historical score was 140. At IDO 7.1
`-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`,
the saved source remeasured at 410. At `-mips1` it scored 260. The existing
`address_temporary` repair staged the address in a local and normalized the
field accesses. Its identical child scored 210 at MIPS II and 0 at MIPS I.
The app verified the exact source again and saved it with the function's
MIPS I profile.

A dry run of the sibling profile's proposal ordering, with the target
listing and shared header, put the exact `address_temporary` child 127th of
172. The first eight slots went to argument-related families. Taking one
proposal per family in generation order would still put the exact child
57th. This case gives the bounded probe a reason to prioritize source forms
that reproduce a separate address computation immediately before a load.
