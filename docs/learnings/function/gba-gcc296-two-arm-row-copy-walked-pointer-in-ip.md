---
title: A two-arm row copier whose walked row pointer sits in ip: a copy per arm, counts in the value local (GCC 2.96, GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-gcse -fno-strength-reduce
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: 80 Thumb instructions that copy a glyph's bytes into
a 240-byte-wide bitmap by halfwords, with one arm for an odd column (first and last byte merged) and one for an even one. The
saved draft scored 5480 under the project's flags. The target keeps the row pointer in r6 (`adds r1, r6, #0; ..; adds r6, #0xf0`).

The source change, and the measured result before and after (scores; isolated judge, then the app's `compiler_experiments`
trial was EXACT and the app recorded 0 for the function; its copy in the ROM's second half was recorded as matched too):

| step | GCC 3.0 `-O2` (scratch build) | GCC 2.96 |
| --- | --- | --- |
| typed C, `while (h != 0)` loops, `s16 *` rows | 1935 | 4410 |
| the masked halfword through a local, `v = *d; v &= K; v \|= *src++; d[1] = v;` | 740 | |
| `mask = 0xFF00;` set in a local behind the guard, the first byte and halfword in locals | 0 | 2895 |
| `y * 240` with 240 in a local (the target's `muls`) | | 2635 |
| the second arm's `d` a local of its own | | 1730 |
| both countdowns in `v`, the local that also builds the halfwords | | 350 |
| `dst += 120;` right after `d = dst;`, then the first byte read at the top of the block and the count stepped before `b \|= a;` | | 0 |

What the compiler's dumps (`cc1 -da`) say:

- `*thumb_addsi3` of 2.96 has a stack pointer alternative, so `row += 240` bytes makes `STACK_REG` the row pointer's cheapest
  class, by 14 against 16 for `LO_REGS`; the allocator's next choice is `ip`. The 16 came from the shared copy `d`, whose own
  costs tie the two classes (`pref BASE_REGS`). With a copy per arm the row pointer prefers `LO_REGS`.
- The rest is allocation order: priority is references by weight over live length. One local for the counts and the halfword is
  allocated early and takes r2; the byte's local has to come after the pointers to be left with r0, so its life is made longer.

Failed experiments that would otherwise be repeated (all under 2.96):

- The step in a local, as for [a loop limit in ip](gba-gcc296-loop-limit-step-local-and-stack-reg-class.md): 1480 in both arms (it
  takes r7 from the mask), 400 in the second arm alone (r7 is free there, so the constant is loaded).
- `do { } while (0)` around the entry add, the copy or the step: 2585 at best. `x++; x--;` on the mask, pointers or counts: no better.
- The first parameter reused as the byte local, for its r0: 105.
- Without `-fno-strength-reduce`: 4635 at best in 192 spellings. `-fno-gcse` is not needed: the final C is 0 without it too.

decomp-repair #5774: `thumb_loop_row_pointer_own_local`, `thumb_countdown_in_spare_value_local` and
`thumb_byte_local_lives_past_counter_step` make the new steps; with `thumb_record_size_in_multiplier_local`, `loop_step_slide` and
`pure_value_chain_inline` the 2895 form reaches 0 without a hand edit.

What is controlled evidence and what is one function: each 2.96 row from 2895 on adds one edit to one source. The register
classes were read in the dumps. The edits from 2635 on are levers for 2.96, not the original's C, which was probably built with GCC 3.0
([gba-gcc-296-near-misses-are-gcc-30](../finding/gba-gcc-296-near-misses-are-gcc-30.md)).
