---
title: IDO spills one indexed address when the index uses an old counter value
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-27
---

A UI update copied four words to a local aggregate, advanced a word counter,
and used an index from the old counter for two successive calls. The saved
draft scored 1568 with IDO 5.3
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`. It read an
uninitialized state pointer, advanced the counter incorrectly, and passed
the wrong field address to the first call.

Restoring those operations and using the table entry bias at each field read
scored 317 with an explicit pointer local for the selected word. IDO then put
the aggregate at `sp+0x30` in a frame of size `0x40`. Removing the pointer and
repeating the indexed access scored 310. Introducing the unsigned postfix
increment as a separate old-counter capture scored 275.

The exact source declared the wrapping counter unsigned, computed
`((s32)state->counter++ >> 2) & 3` directly, and used the resulting scalar
index for each call. IDO spilled the selected word's address at `sp+0x20`,
placed the aggregate at `sp+0x28`, and produced the target `0x38` frame.
The app recorded all 63 instructions as byte-identical.

The `unsigned_member_postincrement_masked_old_value` rule covers the last
source change from a typed checkpoint that already has the restored
operations. The supported shape has an unsigned member and adjacent
snapshot, increment, and masked-index statements. The guard confirms the
target offsets, mask, and common input register in the shift and increment.
The typed checkpoint scored 345 and the emitted child independently scored
0. Seven negative controls produced no candidate.
