---
title: Reload the cached owner before setting the byte flag
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

A 117-instruction N64 menu callback draws two text rows, looks up a preview
halfword, and sets a byte dirty flag when the preview changes. The initial
rewrite corrected the shared coordinate, text arguments, selection table and
state layout. That reduced the saved score from 4438 to 570.

The target computes the combined preview index before scaling it for a
halfword array. Casting the complete index to `u32` kept that operation
order and scored 160. Keeping the index and then the loaded preview in the
same `s32` local reduced the score to 50. An isolated signed full-width
index local scored 1825, and changing the condition's operand order did not
help.

The remaining match used the existing state local for the explicit global
reload after the preview store and for the following byte read-modify-write.
The target's `sh` precedes an `lw` into the same owner register, then
`lbu`, `ori` and `sb` through that owner. Writing the byte update directly
through the global also reloads the pointer, but IDO assigned a different
register to the reload and to the preview lookup. Naming the reload in the
existing local emitted the target's registers and reached exact linked
bytes. Adding `-g3` to the original typed version scored 1260.

The `ido_halfword_store_reload_flag_owner` rule independently generated the
exact child from the 50-point source. It checks the earlier cached owner,
the two member widths, the target reload and byte update, and that the old
local value is dead afterward.
