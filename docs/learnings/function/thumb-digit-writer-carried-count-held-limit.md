---
title: a right-aligned digit writer is a plain s16 for loop; its draft carries the count's shifted copy and one limit local (agbcc)
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

A GBA function of 124 instructions writes a number's decimal digits into an array of 0xB4-byte records from the right
and returns how many it wrote. m2c's draft is a guarded goto loop: a `u16` index, an `s16` count, the count's shifted
copy (`w = n << 0x10`, returned as `w >> 0x10`) and a `limit` local. It scored 365 with register rows in the high
registers (`mov sb, r0` against `mov sl, r0`) and the limit's `subs` in the wrong register.

The source change, and the measured result before and after (the app's judge):

- Typed rewrite, 0 at the first compile: `s16` parameters, `for (i = start; i > start - width; i--)`, `n++` in both arms,
  `break` when padding is off, `u16` return of the `s16` count, the record array subscripted.
- The same from the draft, as edits: drop the shifted copy and return `(u16) n` (365 -> 230); copy the limit into a second
  local after the guard and test that at the latch (alone 805, with the first 25); write the goto as a real loop
  (`goto_backward_loop`, 25 -> 0). decomp-repair rule `thumb_carried_shifted_count_and_held_loop_limit` makes the first
  two as one child, then `goto_backward_loop` matches.

What the target shows: `subs r0, r4, r0; movs r3, #0; cmp r1, r0; ble; mov sl, r0` computes the limit in a scratch
register for the guard and copies it to a saved one inside. The matching C has no limit local: `start - width` stands in
the loop's test and the compiler lifts it. The last 25 were `r9` and `r10` swapped between the record pointer and the
limit; a real loop settled them, probably because its uses are weighted by loop depth (not checked in the dumps).

Failed experiments that would otherwise be repeated:

- `goto_backward_loop` on the draft (365), on the first edit alone (230) and on the second alone (805): no gain.
- The limit written out in the goto loop's tests (1323 to 2603): nothing lifts it there.

What is controlled evidence and what is one function: one function, both ways of writing it judged exact.
