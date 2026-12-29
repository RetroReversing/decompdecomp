---
title: IDO 7.1 model vertex loader uses separate staging locals to match the frame
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A 91-instruction N64 model vertex loader reads a section into a temporary
buffer, allocates staging space, converts three float coordinates per vertex,
and copies the result into permanent storage before releasing the staging
allocation. Its untyped draft scored 3276 on MIPS II and 1364 with MIPS I.

The typed candidate matched the section-directory indexing, the 12-byte vertex
stride, and the checked unsigned division that computes the vertex count. It
also matched the signed positive-count guard and the loop's last float store
in the branch delay slot. Its score of 2 came entirely from the frame allocation
and release using `0x40` instead of `0x48`. The existing checkpoint spill already
matched at `0x30($sp)`.

Defining the staging allocation's byte count separately from the final copy
length, and its base pointer separately from the advancing output cursor,
produced a byte-identical result. Both declarations precede the checkpoint
local. The base initializes the model's vertex pointer and the output cursor.
The output cursor is also reused for the permanent allocation after the loop.
The local judge scored 0, and the app's exact trial and ordinary save verified
all 91 instructions with the same MIPS I profile.

Two other ways of introducing the second local produced the expected frame
size and checkpoint location with different registers. Giving the final
allocation its own pointer scored 100, with `$s0` and `$s1` exchanged across
the function. Naming the section directory entry before reading its length
scored 85, with the same saved registers as the target and different temporary
registers for the address calculations. These measurements apply to one
function. They show that the choice of source locals can affect frame size
and register allocation independently at this profile.
