---
title: A near miss tuned under agbcc: the plain typed C is exact under old_agbcc
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

What the function (or case) looked like and the exact compiler and flags: a 167-instruction Thumb step of a GBA game's
script player. It tests a halfword timer, reads a flag word from one of two tables, and compares a halfword with
`0xFFFF`. The project builds with agbcc; this function is old_agbcc `-mthumb-interwork -O2`. The m2c draft, spelled in
statements and tuned under agbcc, stood at 35 with only register rows: three table rows (`ldr r1, [r0]; lsls r0, r2, #6`
for our `ldr r0, [r0]; lsls r1, r2, #6`) and one compare (`cmp r3, r1` for `cmp r1, r3`).

The source change, and the measured result before and after (scores, isolated judge, then the app):

| source | agbcc | old_agbcc |
|---|---|---|
| tuned draft | 35 | 35 |
| the three rows as `((Game *)g)->actors[i - 4].flags` | 5 | 5 |
| also the compare as `field != 0xFFFF` | 40 | 0 |
| the function rewritten with typed records, `--s->timer == 0`, `(c ? a[i] : b[i - 4].flags) & 0x100` | 225 | 0 |

So the last compare was not a spelling: under agbcc the loaded halfword is local to its block and takes r0, and the timer
moves to another register; old_agbcc leaves r0 to the timer. The sign was that a more natural spelling scored worse under
the project's compiler (5 to 40). Judge that spelling under the other agbcc before looking for another one.

In statements, the rows need the loaded table in the offset's local and the shifted index in the pointer
(`off = *(s32 *)(p + K); p = (u8 *)(i << 6); p = p + off;`): decomp-repair rule
`thumb_loaded_table_pointer_in_index_local`, 35 -> 5, then `constant_local_restore`, 5 -> 0.

Failed experiments that would otherwise be repeated: under agbcc, swapping the compare's operands (5 -> 40), reading the
halfword into a local the function already has (10 to 85), and `fence_solver.py` (30). Under old_agbcc, one local per
table row for the loaded pointer (780, against 0 for one local shared by the three), the sum in one expression (615), and
an `if`/`else` that sets a flags local in place of the `?:` (60).

What is controlled evidence and what is one function: every score is one function's. Why the two compilers place the
halfword differently is not traced in their source.
