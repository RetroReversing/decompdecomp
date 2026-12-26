---
title: A table loader whose load step is inlined twice and whose loop left by goto (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 210-instruction cache lookup: find a slot, reuse it or load a file into it and relocate its pointers, retry while the slot is empty.
Saved best 1940, written with byte offsets through a macro of a macro. A typed rewrite was 320 at the first compile and 0 at the second.

- The load is a `static inline` returning the record, called before the loop and inside it. The slot index is `u16`, the entry a record.
- `while (s != 0xFFFF && tab->e[s].ptr == NULL) { .. }`, then `if (s != 0xFFFF)`: not a guard, a `do`/`while` and `goto end` twice.
- The arm for a slot already loaded is the `else`, after the work (320 -> 0): its store sits just before the epilogue in the target.

From the saved best, one edit at a time: the line `s &= 0xFFFF;` dropped (1660), the loop as a `while` (1030), the early arm out of line
(570), the relocation loops as `for` with a `u16` counter (430), the raw field macro as a member read (30), `(i & 0xFFFF) * 4 + base` (0).
decomp-repair #6661 has a rule for each. The shipped families stopped at 1800, and 2013 children of the state at 44 improved nothing.

`#define FLD(p, t, o) (*(t *)((u8 *)(p) + (o)))` defined as `(((struct { t v; } *)((u8 *)(p) + (o)))->v)` turns every access of such a
source into a structure reference at once: worth one judge run on any best full of raw offsets (570 -> 170, 1940 -> 1540 here).
