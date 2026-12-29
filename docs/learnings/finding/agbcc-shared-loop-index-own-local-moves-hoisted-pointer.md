---
title: agbcc gives a loop's hoisted pointer r8 instead of r6 when that loop has an index of its own
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 2240-byte GBA room trigger handler with six `for` loops over a `u8` index, all right except its registers: the target
keeps an address hoisted out of one loop in r8 (`mov r8, r0`) and the two arguments in r6 and r7, the compiled C had the
address in r6 and everything else one register off.

Rule: `global_alloc` orders the pseudos by `floor_log2(refs) * refs / live_length`. An index shared by several loops has
the references and the live length of all of them. Giving one loop its own index changes the shared one's place in the
order. `find_reg` first tries only registers already in use and not wanted by lower pseudos that conflict, so the pseudo
that now comes first finds r6 or r7 not in use yet and takes r8.

Measured: the loop `for (i = 0; i < count; i++) setObjectType(&objs[i], 0);` with `k` for `i`, the only edit:
15380 to 0 (app, matched). Splitting another loop instead left 11 register rows; splitting every loop is also exact.

The same thing in a 9352-byte function of that game: a flag that shared its variable with a later loop's index put
`&menuObjs[4]` in r7; with a local of its own the address went to r8 and about 60 rows that followed from it went right.

How to see it: compile with `-da` and read the first list in `.greg` ("Registers to be allocated in sorted order"). When
the target has a value in r8 while r7 is free, look for the pseudo that takes r7 just before it, and ask whether that
variable is really two.

decomp-repair rule: `arm_shared_loop_index_own_local` (one loop at a time).
