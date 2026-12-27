---
title: IDO schedules an indexed copy differently after staging the destination
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

An N64 asset-load request computes a source address from an index and a
fixed stride and passes it with a global destination pointer and a length.
An extra index argument in the fitted source came from a register used to
carry the index across the call. The matched callee takes the source,
destination, and length. Correcting the call to that signature still
scored 290.

Assigning the destination pointer to a local before the call improved
290 to 0. The target loads the pointer into the second argument register
while finishing the first argument's address calculation. The accepted C
keeps the index uses after the call and requires no additional stack slot.
The app verified all 43 linked instructions under the existing profile.

Staging just the source offset, introducing a plain index copy, and using
pointer arithmetic for the source each gave 290. Capturing the incoming
index's address increased that to 410. Staging both the source base and
destination also scored 0. These same-function controls isolate the
destination load that changes the schedule.
