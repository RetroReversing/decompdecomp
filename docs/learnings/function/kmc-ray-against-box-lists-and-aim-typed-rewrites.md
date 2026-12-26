---
title: Two large ray functions written from the target with their record types, and what each last step was (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

Two N64 functions of one file, 398 and 646 instructions, whose m2c drafts scored 17426 and 26793. Both were written
once from the target as plain C with the record types of their matched neighbours (ray record on the frame, records
returned by value), judged with the app's judge, then confirmed in the app.

The ray tested against lists of boxes (398 instructions): first compile 2615.

- `if (ABS(d) < r->best.z)` makes GCC compare each arm of the conditional by itself (two `c.lt.s`). The target makes
  the value once (`mov.s; neg.s`) and compares after the join: a local or an inline helper, 2615 -> 5.
- `box = &G[*p]` gives `addu $a1, $a0, $v0`; the target has `addu $a1, $v0, $a0`. `G[*p].member` written at each use,
  with no `box` local, gives it: 5 -> 0 (so does the shipped `pointer_slot_base_local`).

The aim function (646 instructions): first compile 7329. Each step undone by itself in the matched source:

| step | score without it |
| --- | --- |
| `!((flag >> 5) & 1 & (id < K))` as `(!((flag >> 5) & 1) \|\| id >= K)` (`xori; andi; slt; or`) | 1750 |
| `t->info->f` read twice in one arm through a block-local pointer | 1180 |
| `(u16)id` of a signed halfword kept in a `u32` local for two shifts in one test | 1030 |
| `r.cur = f(..)` and `r.cur = g(..)` in two arms: each result in a record local of its own (frame 0x10 larger) | 880 |
| a flag copied into the hit record tested there, not through the ray record it came from | 595 |
| `o->info->f` read across frame stores through a local pointer | 325 |
| `r.hit.y -= t->pos.y` written before the two `best` copies | 280 |
| the second loop's own counter | 50 |
| the point's three conversions before the two narrow member copies, those two swapped | 27 |

decomp-repair rules for these steps: `abs_compared_through_local`, `negated_bit_and_limit_as_or`,
`pointer_member_run_block_local`, `halfword_flag_shifts_word_local`, `record_member_from_calls_own_locals`,
`member_difference_above_two_member_copies`, `narrow_member_copies_after_vector`,
`copied_flag_member_tested_in_copy`. The counter is the shipped `arm_private_rename`.

What did not matter: the ABS local against an inline helper (the same instructions), `>` against `>=` with the limit
moved by one, and whether the converted coordinate is stored by a chained assignment or in two statements.

What is controlled evidence and what is one function: the table is one function's; each row is a controlled pair.
