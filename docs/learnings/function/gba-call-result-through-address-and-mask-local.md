---
title: A call result stored through the local's address after an inlined resolver
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A GBA setup function (192 instructions) with a `static inline` handle resolve, saved best 10: `ldrh r2,[r1];
adds r1,r2,r0` for the target's `ldrh r1,[r1]; adds r1,r1,r0`. Four edits, judged by the app:

1. The never-true `if ((u32)h & 0x10000) h = 0;` between the load and the add keeps the halfword in its register.
   Alone about 7000: the branch stops CSE, so `0x1F` and `0xFFFF` are no longer held in saved registers after it.
2. Holding those constants in locals (`ctl->mC |= (mask = 0xFFFF);`, later `|= mask`; reusing the `level` local)
   brings it to about 1600, and a `u16 **slot` local for the handle's address to 10.
3. The last row pair (`adds r4, r1; adds r0, r4` for `adds r0, r1; adds r4, r0`) is
   `*&stage = resolve(..);`: the addressed local stays in memory through CSE, so the helper's return pseudo is the
   one the first member read uses. 0. Rule `call_result_stored_through_address` (decomp-repair #5311).

Without edit 1, no spelling of the resolver moved the `ldrh` register: inner statements under `do {} while (0)`
(10), `*(vu16 *)h` (15), an open-coded resolve (740), returning the value (445).
docs: see gba-guard-inline-takes-tested-global.md for another inlined-guard case.
