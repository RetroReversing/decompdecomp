---
title: GCC 3.0 Thumb: `adds r0, r3, r1` (offset first) is an integer sum, not pointer plus offset
kind: finding
compiler: gcc-3.0-gba -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-26
---

A 44-instruction GBA header check: the only differing row was the operand order of one `adds`. `(u32 *)(base + (e))`
with a byte pointer puts the pointer first however it is written (`e + base`, `&base[e]` too, score 5);
`(u32 *)((e) + (u32)base)` is exact (app judge). Before it, reusing the list pointer's variable for the computed address
(library family `shared_value_local`) took the draft from 430 to 5.

One function. Rule: decomp-repair `arm_byte_pointer_sum_offset_first`.
