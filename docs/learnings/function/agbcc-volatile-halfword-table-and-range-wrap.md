---
title: agbcc: a ROM halfword table read twice through one entry is volatile, its index an s16 parameter wrapped by two while loops
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

An 86-instruction sound function (The Land Before Time, GBA, sub_08013CE0): wraps a halfword index into 0..0x53, reads a
table entry with a linear step to the next, stores it when it changed and updates a hardware register found through a
table of pointers. Seventeen small-model tries stayed at 1490 (agbcc) with register rows everywhere.

What the target said:

- `ldrh r0, [r1]; adds r4, r0, #0; ldrh r0, [r1, #2]; ldrh r1, [r1]`: a halfword copied after its load and then loaded
  again is a `volatile` read; a plain table's entry is loaded straight into its register and reused. The volatile
  alone took the old best from 1490 to 890 (old_agbcc).
- `lsls; adds; lsrs; lsls; cmp; blt` and the same with `bgt`: `while (arg0 < 0) { arg0 += 0x54; } while (arg0 > 0x53) {
  arg0 -= 0x54; }` on the `s16` parameter itself, no `u16` copy.
- The entry read through a pointer to it (`p = &table[i]; p[0]; p[1] - p[0]`), not three subscripts (3310 -> 230, agbcc).
- The table's address loaded ahead of `lsls r1, r1, #16`: a local, `table = D_08022336;`, set after the loops and before
  the test of the other parameter (210 -> 0, old_agbcc). Set at the top of the block: 1175; between the loops: 235.

The exact source scores 20 under agbcc (four register rows at the record member) and 0 under old_agbcc, so the profile
changed too. Failed: the lerp or the wrap loops as a `static inline` helper (2285 and up).

From m2c's draft, decomp-repair #7910's four rules give 3935 -> 3185 -> 1510 -> 1230 -> 0 (isolated judge). One function's
evidence; the order of the edits is controlled by those steps.
