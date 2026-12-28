---
title: agbcc, a member array read by index in a loop puts the member's address in the dead parameter's register
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

What the function (or case) looked like and the exact compiler and flags:

A 91-instruction GBA function (sub_0800E150, `agbcc -mthumb-interwork -O2`) that adds an entry to a record's event list:
a one-pass scan for free entries, `used++` and the first free slot kept, then four stores and `count++`. The saved best
walked a pointer set above the loop, `e = p->events; do { if (e->delay == 0) { ... } e += 1; i += 1; } while (i <= 0);`.
Its only rows were before the loop: the target has `adds r4, #0x8c; ldr r2, [r4]` (r4 held the parameter, which is
dead from there on), ours `adds r0, #4; ldr r2, [r0]; adds r4, r0, #0`, r0 still holding the address of `count`, the
member just before.

The rule (read in the pass dumps of both compiles): with the pointer loaded above the loop, that load's address is a
pseudo of its own, dead after the load, and the loop pass adds a second one for the later reads of the member, which cse2
turns into a copy of the first. The short one gets r0, and after reload the sum becomes `+4` from the neighbouring member's
address already there. With the member read inside the loop, the loop pass hoists its address and then its load ("Insn 98
... moved to", "Insn 100 ... cond forces 98 ... moved to"): one pseudo, live past the loop, which takes the register the
parameter leaves.

The source change, and the measured result before and after (scores, the judge used):

The pointer dropped, its read written `p->events[i].delay` in the same loop: 255 -> 0 (standalone judge). Written as
`for (i = 0; i < 1; i++)` with typed records it is also 0 (the app's compile_and_diff). decomp-repair's
`counter_companion` (0.6.716) makes the edit in one step from the saved best; no Deep Permuter pass had run on the function.

Failed experiments that would otherwise be repeated:

Keeping the pointer set above the loop and only indexing it, `(e + i)->delay`: 250, the same rows with the `ldr` through r4.

What is controlled evidence and what is one function:

The two compiles differ only in that edit; the score is one function.
