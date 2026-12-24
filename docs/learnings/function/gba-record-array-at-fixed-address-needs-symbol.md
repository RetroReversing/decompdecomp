---
title: A record array at a fixed GBA address needs its symbol for base plus member offset
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

A 130-instruction scan over a list of byte ids, each naming a 0x28-byte record at a fixed work-RAM address. The target
keeps the array base in r6, the scaled index in r2, and reads the word member at 0x18 as
`adds r0, r6, #0; adds r0, #0x18; adds r0, r2, r0; ldr r0, [r0]`.

Written `((Rec *)0x03004C50)[id].unk18`, agbcc folds the offset into the load (`ldr r0, [r2, #0x18]`).
`*(s32 *)(0x03004C68 + id * 0x28)` loads a second pool word instead. With `extern Rec D_03004C50[];` and
`D_03004C50[id].unk18` the function is exact (app judge: 1375 -> 0, from the same clean C). A block-local
`Rec *recs = (Rec *)0x03004C50;` scored 2665.

The repair is decomp-repair's rule `thumb_fixed_record_array_symbol`. One function: no controlled corpus behind it.
