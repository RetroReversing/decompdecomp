---
title: IDO forwards a published row pointer into an indexed call argument
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-27
---

A short wrapper looked up one row of pointers and passed a selected entry to a
helper. The target also stored the row pointer to a global before loading the
selected entry. The saved draft omitted that store. It scored 730 with IDO 5.3
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

With a pointer table and a pointer-valued global, the matching shape was
`published = rows[row]; consume(published[selection]);`. The target built the
global's address with `lui` and `addiu`, stored the row pointer through that
address, and forwarded the stored register as the base for the second lookup.
This source scored 0 and was independently recorded as a byte-identical match.

Keeping the row in a local and using that local after storing it scored 1185.
Staging the unsigned halfword selection in a local scored 40. Staging the
selected pointer after reading it through the global also scored 0. These were
controlled variants of the same function under the same compiler profile.

The `omitted_indexed_pointer_publication` JSON repair recovered the same
publication and readback from the saved draft. Its generated source separately
scored 0. It generated no child for the corrected source or for six controls
with altered store, relocation, index, register forwarding, or return-tail
evidence.
