---
title: GBA sound driver: I/O registers by literal volatile address, and a fade step that is one static inline
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

Two functions of one sound driver, both stuck above 1200 after many register edits on m2c's draft.

**A 74-instruction leaf that sets the sound registers up** (no `push`, ends `bx lr`): halfword stores with `subs r1, #4` and
`adds r0, #2` between them, `movs r3, #0x80; lsls r3, r3, #8; adds r1, r3, #0; strh r1`, and two loops that clear the
wave RAM. Every store is `*(volatile u16 *) 0x04000064 = 0x8000;` with its own address and a plain constant, and each
loop is `p = (volatile u16 *) 0x04000090; for (i = 0; i < 8; i++) { *p++ = 0; }`. The constant's copy
(`adds r1, r3, #0`) and the address steps are the compiler's own; locals for them (`hi = 0x80; hi <<= 8; hc = hi;`) stay
at 1225. Draft 4180 -> 0 under old_agbcc and under agbcc `-fprologue-bugfix`; 805 under agbcc without it (the leaf pushes `lr`).
`[i]` instead of `*p++` sets the zero before the pointer: 60.

**A 112-instruction update that steps halfwords toward a limit, twice**: `movs r6, #0` before the `strh` of the sum, and the
limit's `ldrh` kept in a register of its own (`mov r9, r0`) while a shifted copy is compared. One `static inline` on a record
of three `s16` (`value`, `step`, `limit`) called in both loops; the words and slots are member arrays of the global's record.
From the draft, under old_agbcc: the inline 5595 -> 3320, the member arrays 1970, then a `while` loop and the global by
name 0. The same source scores 2060 under agbcc, worse than the best of 1265 there, so judge a typed rewrite under
old_agbcc before dropping it.

What failed: the helper taking an `s16 *` and reading `f[0]`, `f[1]`, `f[2]` (3570 where the record gives 2560); an outer
word address written `G + 0x10 + i * 4` (650 to 2560: the loop is strength-reduced and counted down).

decomp-repair #7900: `gba_io_literal_stores_volatile_halfwords`, `thumb_step_toward_limit_static_inline`,
`thumb_offset_walk_as_member_arrays`. All scores are from the app's judge run standalone; both matches are recorded in the app.
