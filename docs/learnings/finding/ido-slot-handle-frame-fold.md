---
title: IDO 5.3 recovers a slot cleanup frame after two local inlines
kind: finding
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-26
---

A 32-instruction N64 slot cleanup function checks the active bit, clears a byte flag and
releases a nonzero handle. The target uses a 0x20-byte frame and saves the selected slot
address at stack offset 0x1C around the release call. The initial IDO 7.1 MIPS II profile
scored 986. With the saved source under the IDO 5.3 MIPS I profile, the score was 3.

The `field_pointer_local_read_again` repair inlines the handle read in the test and call
instead of keeping a separate local (3 to 2). In the source, this places the plain handle
read after the disjoint byte-flag store. The linker matches the target's scheduled load
order. Then `frame_copy_local_fold` writes the static array base and scaled parameter
directly at the slot uses (2 to 0). The resulting frame and the address save and reload
match the target. The app saved the exact source with the alternate profile.

These are comparisons on one function. The existing repairs generated both edits without
manual source changes.
