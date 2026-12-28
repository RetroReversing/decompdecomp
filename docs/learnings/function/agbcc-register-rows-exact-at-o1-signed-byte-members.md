---
title: agbcc register rows left at -O2 and exact at -O1: the byte step was on s8 record members
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

A 100-instruction GBA fade handler: it writes a signed byte level to a blend register, tests and clears a one-bit flag, calls
a callback, walks four table rows, then steps the level by a neighbouring byte and clamps it to 0..15.

The saved best stood at 70 with 14 register rows only (`movs r3, #0x91` in the target, `r1` in ours, from the top of the
function on). Under `old_agbcc -O2` it was 40, and 5 with a test that can never be true. The same C was exact at `-O1`,
under both compilers. That was not the function's level: plain typed C was exact at the project's own `-O2` profile, so no
per-function profile was needed. When a tuned best is exact at `-O1` only and its neighbours are `-O2`, write the typed C
first.

What decided the rows was one edit at the other end of the function. The best had two byte pointers and locals for the sum
and the zero; the source had `p->level += p->step; if (p->level < 0) { p->level = 0; p->step = 0; }` on `s8` members (70 -> 0).

From m2c's draft (1465), each measured by the judge:

- the step on record members: 525. The same statements on `*(u8 *)` or `*(s8 *)` casts: 940, because the zero is then loaded
  in each arm and not once before the store.
- the sum written step first (`p->step + p->level`): the two address registers swap, 40 from the finished source.
- the flag as a one-bit field alone, after the step: 810. The table row as a member of an array inside the pointed-to record
  (`adds r1, #0x14; adds r1, r1, r0; ldr r0, [r1]`) alone: 670. Both: 0.
- a table of records with the word at 0x14 of each row (`table[i].word`) folds the constant into the load: 810 with the rest
  typed. The array starts at 0x14 inside the table record.

The permuter's steps are decomp-repair rules `thumb_byte_step_sign_test_members` and
`thumb_low_flag_and_offset_table_members` (#7816): the draft goes 1465 -> 525 -> 0, the saved best 70 -> 0.
