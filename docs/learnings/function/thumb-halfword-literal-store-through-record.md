---
title: Thumb, a halfword literal stored through a one-member record takes r2 and leaves the address r3
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 66-instruction GBA box filler (a map pointer and
a fill halfword stored to globals, a loop of `long_call` RAM calls, the fill changed, one more row), `camelot-gcc -O2 -mthumb
-mthumb-interwork -mcpu=arm7tdmi`. The target has `ldr r2, =0x00000004; ldr r3, =D; strh r2, [r3]` at both stores;
`D = 4;` gives the address r2 and the constant r3.

The source change, and the measured result before and after (scores, the judge used), app judge:
- fixed addresses as `extern` symbols, and the last RAM callee returning `s32` instead of `void` (its constant arguments
  then load in the target's order): 535 -> 320. Symbols alone, with the callee still `void`: 535;
- `typedef struct { u16 v; } Fill; extern Fill D; Fill fill; fill.v = 4; D = fill;` at both stores: 320 -> 0. The first
  store alone 15, the second alone 305.

Failed experiments that would otherwise be repeated: a pointer local, `*(u16 *)0x0300....`, `volatile`, `s16`, a member
stored directly (`D.v = 4;`), `-fno-schedule-insns`, `-fno-gcse`, `-fno-regmove`, `-fno-force-mem` (all 320); a `u16` or
`s32` value local, or a `static inline` setter with a `u16` parameter (4720: the constant becomes `movs r2, #4` and the pool
moves); a record local with an initialiser (4230); `-O1` or `-fno-schedule-insns2` (1955).

What is controlled evidence and what is one function: one function and its copy 0x80000 above, which the same source
matches. decomp-repair rule `thumb_halfword_literal_store_through_record` (#5700) writes the stores, gated on the target
holding the constant in r2 and the address in r3.
