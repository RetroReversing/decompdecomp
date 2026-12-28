---
title: Add a halfword velocity to its field on the two fields, position first, for adds r0, r3, r7 (old_agbcc)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

What the function (or case) looked like and the exact compiler and flags:

An 89-instruction GBA bobbing update, old_agbcc -mthumb-interwork -O2, with the same step in two loops: test a halfword
velocity, add it to a position, count down, and negate the velocity at the end of its period. The target reads the
velocity twice before the test (`ldrh r3, [r1, #2]; movs r7, #2; ldrsh r0, [r1, r7]`), then the position and the sum are
`ldrh r7, [r2, #0x14]; adds r0, r3, r7`. The draft kept the first read as a local, `d = *(u16 *)(q + 2);`, and its only
two wrong rows were the sums, `adds r0, r7, r3`.

The source change, and the measured result before and after (scores, the judge used):

10 to 0, exact in the app under old_agbcc. The local goes, and the sum is written on the two fields, the position first:
`if (*(s16 *)(q + 2) != 0) { *(u16 *)(p + 0x14) = *(u16 *)(p + 0x14) + *(u16 *)(q + 2);`. The `ldrh r3` above the test
stays without the local: the compiler makes it by itself. `+=` gives the same code, and so do typed records with `s16`
members (`p->osc.pos += q->vel;`), the form that was saved. decomp-repair #7805's rule
`thumb_halfword_step_added_to_field_in_place` makes the edit.

Failed experiments that would otherwise be repeated:

- With the local, every spelling of the sum stays at 10: either operand order, `+=`, the sum or the position through a
  temporary, `d` accumulated.
- Without the local but with the velocity first, `*(u16 *)(q + 2) + *(u16 *)(p + 0x14)`: 10.
- Under agbcc (the project's default) the same source is 20, not 0: that compiler loads the position into `r0`
  (`ldrh r0; adds r0, r3, r0`). `ldrh r7` for a value used once pointed to old_agbcc.

What is controlled evidence and what is one function:

One exact function; each spelling was judged on it. Which pass orders the operands was not traced.
