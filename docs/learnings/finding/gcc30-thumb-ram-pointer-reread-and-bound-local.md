---
title: GCC 3.0 Thumb: a RAM pointer reloaded at every join, and `cmp #0x70; blt` for a >= bound
kind: finding
compiler: gcc-3.0-gba -O2 -mthumb
evidence: verified
date: 2026-12-26
---

A 90-instruction GBA function works on one record through a pointer at a fixed work-RAM address. The target
loads that pointer (`ldr rN, [r0]`) again in every region, also at the head of a join reached after a block that
stored nothing the pointer could alias, and one test reads `cmp r3, #0x70; blt` after `cmp r3, #0; ble`.
Judged by the app's judge, `-O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi`.

From m2c's untouched draft:

1. The draft does not compile: `*((i * 4) + M2C_FIELD(p, s32 *, 0x10))` is a dereference of an integer. With
   `*(s32 *)(...)`: 930. Rule `m2c_field_word_index_deref`.
2. Each `*(void **)0xADDR` / `*(s32 *)0xADDR` read of the pointer made volatile: 570. Without it the load is carried
   across the join, or copied onto the path that stored (a pointer or `s32` spelling of the read did not change that).
   Rule `arm_m2c_ram_pointer_reads_volatile`.
3. `s32 bound = 0x70;` before the outer `if (v > 0)`, then `if (v >= bound)`: 220. Rule
   `arm_nested_at_least_bound_local_before_if`.
4. `v - 0x70` computed before the sum it is added to (`named_sum_difference`): 0.

Failed: the local declared directly before its own `if`, or a `({ s32 b = 0x70; b; })` expression in the
compare, keeps GCC's `cmp #0x6F; ble` (score unchanged, 350). One function; the volatile reads may stand for
something else in the original source.
