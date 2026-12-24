---
title: A fresh zero stored where a local is already known 0 is a value from an inline (old_agbcc)
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-24
---

A 124-instruction GBA fade handler (jackiechandh sub_0800C390). In the `else` arm of `if (done != 0)` the target stores
a halfword zero with a new register (`movs r1, #0; ldr r0, =rec; strh r1, [r0, #0x10]`). `rec.pos = 0;` stores the
register of `done`, which cse knows is 0 there (`strh r6`, score 365 in an otherwise exact source).

Exact (0): `static inline u16 inline_zero_u16(void) { return 0; }` and `rec.pos = inline_zero_u16();`.

Measured, not exact: the zero passed as a parameter of an inline (`u16` or `u32`), a local `z = 0`, `done * 0`,
`done & 0`, `(s16) 0` (all 365); a `volatile` member or cast (205: adds `ldrh` before the store);
`*(volatile u16 *)&rec.pos = 0` (350); `-fno-cse-follow-jumps`, `-fno-cse-skip-blocks`, `-fno-gcse`,
`-fno-rerun-cse-after-loop` (365 or worse).

Repair: decomp-repair `thumb_zero_store_inline_value` (RetroReversing/decomp-repair#5314). One function; the
spellings above were measured on it.

Also seen, not matched: old_agbcc and agbcc kept `cmp rX, #0` after `subs rX, #1` in every counted loop tried at -O1
and -O2, so a target with `subs r6, #1; bne` and no `cmp` (jackiechandh sub_080007A8, which also returns with
`pop {.., pc}`) is probably hand-written assembly or another compiler's output.
