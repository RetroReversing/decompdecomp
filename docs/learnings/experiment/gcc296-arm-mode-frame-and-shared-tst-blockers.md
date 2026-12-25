---
title: GCC 2.96 ARM mode cannot sink `sub sp` below pointer loads, nor share one `tst` between several ifs
kind: experiment
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: observation
date: 2026-12-25
---

Two functions of the ARM run in gba-gcc296-arm-mode-functions-without-thumb.md, and their copies, that stay open.

- **A glyph drawer, 60**: every instruction is the target's except `sub sp, sp, #n`, which the target has below loads through a pointer. 2.96's
  `arm_expand_prologue` writes a clobber of the stack after the `sub sp`, and every load not known to be constant depends on it. Only objects
  declared `const` are marked so, and loads through a pointer to `const` are not. No C or flag tried moved it.
- **A pixel writer**: one `tst r, #1` in the target serves several conditional runs. 2.96's `tst` patterns are made by combine, for a compare with
  a single user, so repeated `if (x & 1)` keep `and` then `cmp #0`. Not reached by any spelling tried.

Both reasons come from reading the compiler's source, on one function each.
