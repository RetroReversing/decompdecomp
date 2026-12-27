---
title: agbcc: a literal table address is reloaded into the next spill register; a symbol takes the lowest free one
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-27
---

Two GBA functions (58 and 64 instructions, `agbcc -mthumb-interwork -O2`) with one register row each: the target's
`ldr r1, =TABLE; adds r4, r0, r1` against `ldr r2, =TABLE; adds r4, r0, r2`, with the table address written as an
integer in a sum (`(u16 *)(0x030037B0 + i * 2)`). `-dg` shows the constant as a reload ("Spilling for insn N"), which
takes spill registers round robin.

`extern u16 D_030037B0[]; d = &D_030037B0[i];` gave both functions 10 -> 0 (app judge). Rule
`thumb_constant_base_sum_as_extern_element` (decomp-repair #7571) writes it.

No effect: the addend order, a `u16 *` base cast and index, `((u16 *)ADDR)[i]`, a base or offset local (all stayed 10).

A separate case in the same session: `(s16 *)(base + i * 0x7C)` with a `u8 *base` local gives `adds r5, r6, r5`;
the integer sum with the index first, `(i * 0x7C) + (u32)base`, gives the target's `adds r5, r5, r6` (334
instructions, 5 -> 0; `arm_byte_pointer_sum_offset_first` now takes an unparenthesized product).

One function each for the addend-order case; two for the symbol case.
