---
title: IDO 5.3 forwards a nested global pointer into a direct halfword store
kind: function
compiler: IDO 5.3
evidence: observation
date: 2026-12-26
---

A 14-instruction N64 state setter copies an inner record pointer
from the current state to a secondary global, writes a halfword on
that record, then updates the current state's callback. The target
forms the two global slot addresses in separate registers. It carries
the loaded inner pointer directly from the secondary global store to
the halfword store.

Assign the inner pointer directly to the secondary global and write
the halfword through that global. The original field-access macro and
the equivalent typed record views both scored zero under
`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.
The saved draft used a local pointer for the load and subsequent field
store, which scored 290. Keeping that local while adding typed record
views or qualifying it with `register` still scored 290.

The existing `m2c_temps_written_in_place` family reached zero in one
step from the saved source. Its version kept an unused declaration.
Removing the declaration still scored zero in the app judge. This is
one measured leaf case. The related
[typed global readback case](ido-typed-inner-global-readback.md)
also includes a library call and a read-modify-write of the halfword.
