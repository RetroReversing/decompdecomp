---
title: agbcc union pointer keeps irq vector order
kind: finding
compiler: agbcc_arm -O2
evidence: observation
date: 2026-12-31
---

What the function (or case) looked like and the exact compiler and flags: a GBA ARM function built with agbcc_arm -O2
saves, replaces and restores the IRQ vector at 0x03007FFC around I/O register accesses. The scheduler moved the vector
accesses past the I/O accesses, and `volatile` on that RAM word had looked like the only fix.

The source change, and the measured result before and after (scores, the judge used): declare the vector as
`union IrqVector { void *handler; u16 half[2]; }` and pass its address to small inline helpers; the load has to go
through the helper, the stores can be direct. Together with the function returning its callee's s32 (it was declared
void), the app judge went from 1605 to 0.

Failed experiments that would otherwise be repeated: a plain `u32 *` or `void **` in the same helpers needed
-fno-strict-aliasing and still left 2 rows different.

What is controlled evidence and what is one function: one function, no controlled test.
