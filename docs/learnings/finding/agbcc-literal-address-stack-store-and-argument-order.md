---
title: agbcc literal address stack store and argument order
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-29
---

A GBA game's small functions under agbcc -mthumb-interwork -O2, scored by the app's judge. Each change is now a
decomp-repair rule (RetroReversing/decomp-repair#8333).

- A table at a literal address: the integer sum `(0x02032654 + i * 2)` shifts the index before loading the address;
  `extern s16 D_02032654[]; D_02032654[i]` loads the address first. With a byte index, hold `i << 0x18` in a local.
  11 functions, 60-265 -> 0.
- `sp0 = 0;` on an address-taken s16 builds the zero first; `*(s16 *)&sp0 = 0;` takes `mov r2, sp` first.
  2 functions, 210 -> 0.
- `f(0xD, 0xFFFF, 0)` loads r1 before r0; a `static inline` wrapper `w(s32 a) { f(a, 0xFFFF, 0); }` called as
  `w(0xD)` gives `movs r0` first. 2 functions, 200 -> 0. Locals, casts and prototype types had not moved it.
- A u16 member times a call's result, stored as a halfword: a u16 return (`((u16 (*)())f)(x)`) gives the target's two
  copies around `muls`. 2 functions, 210 -> 20 under agbcc and 0 under old_agbcc.
- A call result stored to a byte member before its zero-extension: read the member back instead of the temporary
  (the existing rule `stored_local_read_from_its_place`). 2 functions, 60 -> 0.

Open: two u16 fields of a 32-byte record at a literal address match only as a declared record array
(`D[i].a`, 0); a cast of the address to the record, or a byte pointer into a byte array, stays at 60.
