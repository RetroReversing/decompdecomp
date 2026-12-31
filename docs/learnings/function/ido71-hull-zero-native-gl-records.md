---
title: IDO 7.1 hull-zero conversion with audited native GL records
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A native hull-zero conversion corresponds to the public Quake `Mod_MakeHull0` routine in `WinQuake/gl_model.c`.
The routine allocates collision nodes, copies hull metadata and converts each render node's plane and children into
indices. Negative child contents remain signed contents; nonnegative children and planes are indexed within their
actual model arrays. The saved source scored 3893, while an older note reported an unpublished typed candidate at
124 with opaque prefix and suffix storage.

Starting from the public routine body and declaration order, rather than tuning that candidate, reproduced the
native frame, spills, registers and nested loops. The remaining work was to establish the real record layouts.
The final audited reconstruction matches all 90 instructions under the full profile above. Independent normal
judging, an exact compiler trial, ordinary submission and an independent saved diff all confirmed score 0.
No game source, ROM bytes or private addresses are included here.

The native node is 52 bytes: contents and visibility words, six floating-point bounding values, a parent pointer,
a plane pointer, two child pointers and two halfword surface fields. The native node loader writes those floating
bounds, stores the plane at offset 0x24 and children at 0x28/0x2C, then advances by 0x34. The plane is 20 bytes,
the collision node is eight bytes with signed halfword children, and the hull is 40 bytes. These are real fields,
not storage inserted to reach an offset. The allocator's native implementation consumes size and name and returns
an aligned payload pointer; an integer-returning or extra-argument declaration is unnecessary.

The public GL model header matters: unlike the software model header, it contains a clipping-box flag and separate
clipping bounds. Native model consumers establish a 16-byte name, need-load word at 0x10, model type at 0x14,
frame count at 0x18, synchronization type at 0x1C and graphics bounds starting at 0x20. The desktop model flags word
before those bounds is absent from this native layout. With the genuine GL clipping fields, the plane pointer is
at 0x6C, node count and pointer at 0x88/0x8C, and hulls start at 0xB8. Four hulls put the cache member at 0x16C;
the native model allocator explicitly requests 0x170 bytes, independently corroborating the complete extent.

Measured experiments: the public body with an initially incorrect software-model header scored 900, with only six
model-member offsets differing. A tentative GL record with a 12-byte name and the desktop flags member then scored
0, but it was **withheld** when consumer review disproved those header declarations. Correcting the unused hull
count from three to four preserved 0. The final correction to the proven 16-byte name and omission of the desktop
flags member also preserved 0. Only this final audited source was submitted. Equal bytes for the fields this routine
uses did not validate the earlier, incorrect interpretation of other members.

This is one verified reconstruction, not proof of the original declarations or a compiler mechanism. The public
body and declaration order were successful together with the native records; their individual effects were not
isolated. No padding, extra automatic roles, volatile accesses, forced registers or uninitialized locals were
needed. A general C-only repair cannot infer a foreign record layout from this result: native producers, consumers,
allocation sizes and genuine array membership supply the evidence. No new safe generic rewrite was established.
