---
title: a bit-by-bit byte reader ORs into a word and narrows it at the join (agbcc)
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-25
---

A GBA serial-chip byte reader (30 instructions, agbcc `-mthumb-interwork -O2`): eight passes, each `if (bit()) v |= mask;`,
and the byte is returned. The target jumps over `orrs r5, r6` alone, extends at the join (`lsls r0, r5, #0x18; lsrs r4,
r0, #0x18`), copies back (`adds r5, r4, #0`) and returns `r4`.

The source change, and the measured result before and after (the app's judge records 0): m2c's draft had everything but the
accumulator's type. `u8 v;` with `r = v; v = r;` in the loop scores 50 (register rows only, besides the branch's own row);
`u32 v;` with the same two copies into and out of a `u8 r` scores 0. `s32 v` is 0 as well, and so is returning `v` in
place of `r`, or `v = r = v;`.

The library's `narrow_widening` makes the change in one step (`prove_chain.py`, 50 -> 0), so no new repair was needed.

Failed experiments that would otherwise be repeated: a plain `u8 v` with no copy (180), `v = (u8) v;` on a `u32` (170),
`v &= 0xFF;` (565), `v = (u8) v; r = v;` (40), the conditional as a ternary on a `u8` (485).

One function; the rows above are controlled edits of that one source.
