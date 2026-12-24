---
title: GCC 2.7.2 fold regroups y + (h + 1) as (y + 1) + h; rect coordinates that add the constant first
kind: finding
compiler: gcc-2.7.2-kmc
evidence: verified
date: 2026-12-24
---

Hydro Thunder func_80211004 (878 instructions, F3DEX2 strip blitter), gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2 -g`,
app judge.

The target computes a rectangle's far corner as `addiu v0,s6,1; addu v0,s7,v0` (h + 1, then y + that). `(y + (h + 1)) * 4`
compiles as (y + 1) + h, sharing y + 1 with the near corner: fold moves the literal constant out of the parenthesis.

- `(y + (s16) (h + 1)) << 2` keeps the grouping with `addiu`: 165 -> 0. With `* 4` the same cast gives `ori` (200).
- `s32 h2 = h * 2 + 1; ... y + h2` in the block that uses it keeps it for the other rectangle (325 -> 165).
- `-g` was required (1540 -> 360 on the same source).

Failed, so not worth repeating: swapping operand order, `<< 2` for `* 4` alone, `(s32)`/`(u32)`/`(long)` casts, `++` and
comma forms, statement expressions and `static inline` helpers (allocation moves, thousands).

Controlled evidence: the snippet forms above were compiled alone with unknown operands and all regrouped; the rest is one
function.
