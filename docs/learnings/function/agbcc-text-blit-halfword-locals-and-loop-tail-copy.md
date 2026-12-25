---
title: agbcc text blit halfword locals and loop tail copy
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-25
---

A 144-instruction GBA text blit (a character remap ladder of `if (c == k) c2 = n;`, then two tile writes),
`agbcc -mthumb-interwork -O2`. m2c's draft, already tuned to 805, differed in 45 register rows and a few others.

Four source changes, each a step down, judged by the app's judge:

1. A word parameter read as `(((u32) x << 16) >> 11)` is a `u16` with `x << 5` (`lsls r2, #0x10` ... `lsrs r2, #0xb`): 805 -> 725.
2. The copy local is `u16`, not `u8`: the sum is zero-extended from sixteen bits (`lsls #0x10; lsrs #0x10`): -> 430.
3. `v = c;` at the head of the loop body belongs before the loop and at the body's end (`ldrb r0; adds r4, #1;
   adds r2, r0, #0; cmp r0, #0`): -> 235.
4. `*dst = (u16) (((u32) ((c2 << 16) + K) >> 16) | X);` is `c2 = ...; *dst = c2 | X;` (`orrs r2, r0; strh r2`): -> 0.

Failed: `c2 += K` instead of the shift spelling of step 4 (505: GCC adds a byte immediate); fence_solver found no
plan at 235; the library's 628 children of the 805 source had none that improved on it.

The four are decomp-repair rules `thumb_scaled_halfword_parameter_u16`, `thumb_u8_local_widened_to_halfword_sum`,
`thumb_loop_head_copy_to_tail` and `thumb_stored_halfword_staged_in_source_local` (decomp-repair PR 5565). One function:
the rules are checked on it and on negatives, not on a second match.
