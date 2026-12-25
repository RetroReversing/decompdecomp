---
title: a large agbcc main loop, registers from duplicated arms and spill slots from the order of the locals
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 6,492-byte GBA level routine (setup, then a
main loop with two item-collision loops), `agbcc -mthumb-interwork -O2`. A complete typed draft with the right control
flow had 676 differing aligned rows and a frame of 60 bytes where the target has 56.

The source change, and the measured result before and after (scores, the judge used): differing rows in a byte
comparison of the function linked at its real address, one step at a time.

- 676 to 578: a guarded flag store followed by a restore (`if (hit > 0x3B) flag = 1; x = old; blocked++;`) written out in
  both arms, `if (hit > 0x3B) { flag = 1; x = old; blocked++; } else { x = old; blocked++; }`. Jump2 merges the arms
  again (partly, when the arms got different scratch registers: a repeated `mov` and `lsrs` before a shared tail is the
  sign), but the extra references gave `blocked` the saved register that the address of a global array held before. The
  array's address is then loaded where it is used. The same step made pointer globals `GameSpr *D[2]`: loaded again
  after each store through them, where a plain pointer global is loaded once.
- 578 to 145: the two "old position" locals declared once for the function instead of once in each block.
- 145 to 17: a byte copy of a member held in the loop counter (`j = dir;`, both `u16`), a `u16` key mask, an if/else in
  the order of the target's branch, and `tx = x >> 4` read back from the member just written, not from the local,
  which lets loop.c hoist the shift.
- 17 to 6: a read whose value is not used (`oldY = y;`, assigned again later). Flow drops the load and keeps the address of the
  record, so the address is loaded before the statements that follow.
- 6 to 0: the last rows were two exchanged stack slots (`frame + 1` and `i * 2`, both values the compiler saved for
  reuse). Only the order of the declarations changes them. Locals that live in registers were moved among the ones that
  live on the stack, whose own order has to stay; the 25th random order was exact.

Failed experiments that would otherwise be repeated: for the exchanged slots, `x += d` or `x = d + old` for
`x = old + d`, `frame += 1`, and which of the two old positions is read first: all stayed at 6 rows or got worse.
Moving a local that lives on the stack among the others exchanged more slots (18 rows).

What is controlled evidence and what is one function: one function. The bytes are exact. The reasons (register
priority, hoisting, the numbering of saved values) are read from the output and were not checked in RTL dumps.
