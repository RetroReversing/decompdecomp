---
title: Element 1 passed on after two stores, and a flag byte read as an unsized array (SN GCC 2.8.1)
kind: finding
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

A 70-instruction N64 menu setup function stores a value to elements 0 and 1 of a record table and passes element 1's
address to a call under a guard on a byte flag. SN GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64, judged by the app's judge.

The source changes, from a plain typed rewrite (590):

- `p = table; p[0].f = 2; p[1].f = 2; .. g(&p[1])` as `table[0].f = 2; p = &table[1]; p->f = 2; .. g(p)`: 590 -> 60.
  The target keeps `table + 0x4c` in `$a0` and the 2 in `$a1` for both stores and the stack argument (decomp-repair
  rule `second_element_pointer_store`).
- The guard's flag `extern u8 F;` as `extern u8 F[];` read as `F[0]`: 60 -> 0. The remaining rows were the order of the
  flag's load and the store to element 0: the scalar load was moved above the store, the array one stays below it
  (family `unsized_extern_array`). The same declaration change alone left 590 unchanged.
- A field store through a global record needs a pointer local (`L *l = &D; l->count = n;`) for `lui; addiu; sw off()`;
  `D.count = n` folds into `%lo` (605).
