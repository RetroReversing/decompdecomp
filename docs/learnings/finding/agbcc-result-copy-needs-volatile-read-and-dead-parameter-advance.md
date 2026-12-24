---
title: A result copy before a member load needs a volatile read and a later dead use in the parameter
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 24-instruction GBA leaf: a relocated handle is resolved, a flag is set in the record's member, and a register is
written from a halfword of the parameter. The target copies the resolved value and loads through the copy
(`adds r2, r2, r1; adds r1, r2, #0; ldr r2, [r1, #0x18]`); the candidate, with every register already right,
loaded through the source and had no copy (app score 355).

The source change, on a candidate that reuses `h` (handle, record, register address) and `base` (anchor value, copy,
constant), and app judge results:

| edits | score |
| --- | --- |
| neither | 355 |
| `h = *(volatile u32 *)(base + 0x18);` instead of `h = (u32)((Rec *)base)->m18;` alone | 3 differing rows (local compile) |
| dead `arg0 += base;` as the last statement alone | 3 differing rows (local compile) |
| both | 0 (byte-identical) |

Reading the RTL dumps: without a later use, combine folds `base = h` into the load (the volatile access prevents
that, inferred from the behaviour, not read in combine.c). With only an unused local as the later use
(`d = base; d += base;`), the first cse keeps `base` but the dead statements are deleted before the rerun of cse
after loop optimisation, which goes back to `h`; a dead advance of the parameter, which has real uses, survives until
flow. `make_regs_eqv` in cse.c keeps the register whose last use is later.

Failed experiments that would otherwise be repeated: `do {} while (0)` around the copy or the load, `c = base;` on an
unused local, a static inline resolve helper returning the value (the parameter is copied out of `r0`).

Controlled evidence: the four rows above on this one function; no other function has been tested.
