---
title: A sprite row's loop limit stuck in ip: its step in a local that gets no register (GCC 2.96, GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-gcse
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 115-instruction Thumb function that writes a row of
sprite entries in a loop (`x += 8`, clamped to the limit), two closing entries, then calls the box drawer. m2c's draft was 5193
under the project's flags. The target keeps the limit in r7 (`cmp r5, r7; ble; adds r5, r7, #0; subs r5, #8`), copies a
parameter at entry (`mov r12, r1; mov r11, r12`) and reuses `r12` for the parameter's new value.

The source change, and the measured result before and after (scores; isolated judge, then the app recorded 0 for the function
and its copy at another address):

| step | GCC 3.0 (scratch build) | GCC 2.96 |
| --- | --- | --- |
| typed records, `-fno-gcse` (3368 or more under 3.0 with gcse on), the parameter itself changed: `s32 oy = y; y = y + h - 3;` | 1630 | 3860 |
| the limit in a local set before the loop (`lim = end - 8`), read in the test and in `i = lim - 8` | 385 | 3845 |
| set-up order `end`, `last`, `i`, `lim` | 0 | 3750 |
| `s32 step = -8;` at the function's head, `i = lim + step;` | | 840 |
| the literal stored twice to one member (`o->c = 0x208`) through a one-member record set once | | 120 |
| two member stores and the counter's store `volatile`, the counter's load plain: `*(volatile s32 *)&G->n = G->n + 1;` | | 0 |

What the compiler's dumps (`cc1 -da -fsched-verbose=5`) say:

- 2.96 has a register class `STACK_REG`, and `*thumb_addsi3` an alternative for `sp` plus a small constant. `lim - 8` in the
  loop makes that class the cheapest for `lim` (`pref STACK_REG` in `.lreg`: 0 against 10 for `LO_REGS`). None is free, so the
  second choice walks the allocation order, which has `ip` before r4-r7. 3.0's cost dump has no such class.
- With the step in a local the add is of two registers and `lim` prefers `LO_REGS`. The step has the lowest priority but one; every
  register is taken, so it gets none, and reload writes its constant back: `adds r5, r7, #0; subs r5, #8`. It leaves no code only
  because the function is that full. Where a register is free the constant is loaded instead.
- 3.0 makes the counter's store depend on the two `strh` before it, 2.96 does not, so its second scheduler takes `str r3, [r2]`
  first. With all three volatile they stay in order; the plain load may still move above the `strh`.

Failed experiments that would otherwise be repeated:

- About 6,000 combinations of statement orders, types, fences and local splits without the step's local: `lim` stayed in `ip`.
- For the counter: 3,456 store orders with volatile casts on any of the stores, a pointer or value local for the count, or a
  volatile `n++`, each with and without `-fno-strict-aliasing`: the row stayed. A volatile load is held back too.
- `end - 8 - 8` or `i = end - 8; i -= 8;` in the clamp: cse joins them to `end - 16`, under both compilers.
- `-O2`'s passes at `-O1`, `-fno-regmove`, `-fno-force-mem`, `-fno-strength-reduce`, `-frename-registers`: no better.

decomp-repair: `thumb_loop_limit_step_constant_local`, `thumb_member_literal_stores_one_record` and
`thumb_record_stores_before_counter_store`, which take the 3750 form to 0 in three steps.

What is controlled evidence and what is one function: each row is one edit on one source. The register class and the scheduler's
dependences were read in the dumps. The last three rows are levers for GCC 2.96 and not the original's C, which was probably
built with GCC 3.0 ([gba-gcc-296-near-misses-are-gcc-30](../finding/gba-gcc-296-near-misses-are-gcc-30.md)).
