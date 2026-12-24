---
title: gba constant address cast folds `field |= 0xFFFF` to a plain store
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 258-instruction menu loop with a fixed IWRAM record. The target keeps `ldr r0, =0xFFFF; adds r6, r0, #0; ldrh r0,
[r4, #0xC]; orrs r0, r6; strh` for one u16 member and reuses `r6` in a later `orrs r6, r2` for another. The m2c draft
reached the record through `((struct R *)0x0300....)->member` casts and wrote `tmp = (u16)(p->m | 0xFFFF); p->m = tmp`.

The source change: declare the record as an extern symbol (`extern R D_0300XXXX;`), write `D_0300XXXX.m |= 0xFFFF;`
for both members, and set two byte members through a `static inline` setter taking the record pointer and the value
(so the constant is materialised between the address load and the first store). Judged by the app's exact judge:
1105 -> 0 (all three together). Single edits: `|=` on the cast record 1585 (worse), extern symbol alone 1525,
symbol plus `|=` 210, the last rows being only the order of `movs r0, #0x1F` against the address load.

Failed: the whole library's `prove_chain` on the saved best stopped at 1040.

One function; the constant-address part has one more example in `gba-literal-iwram-addresses-as-symbols`.
