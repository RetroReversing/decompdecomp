---
title: agbcc angle interpolation: halfword locals and record elements, not shift pairs and byte offsets
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A GBA function that interpolates an angle between two 16-byte keys, 103 instructions. Its best stood at 1185 after about
50 hand variants, all of them register spellings of a draft with explicit `<< 0x10` / `>> 0x10` pairs and byte offsets.

**What the target shows.** `adds r5, r3, #0` (a copy of the loaded count), `ands r2, r0; mov ip, r2` (the masked fraction
in `ip`), `lsls r0, r7, #0x10; asrs r5, r0, #0x10; adds r7, r0, #0` (one value held shifted and sign-extended), and the
key's address added again (`adds r0, r2, r6`) on the last path.

**The change.** A fresh typed rewrite: `s16` for every halfword local, compared and negated as they are; `keys[idx - 1].a`,
`keys[idx].b`, `keys[idx + 1].a` on a record array; and two details that decide the registers:
- `s16 frac = t & 0x3FF;`: 840 with an `s32 frac`, 0 with the `s16`.
- the count read inside the test, `if ((t >> 0xA) >= (count = track->count))`, after the first read of
  `track->count` for the keys' address: 60 with the assignment on its own line before the `if`, 0 inside it. Reading
  `track->count` at every use gives 335.

One `ret` local for both paths; an early `return keys[idx].a;` duplicates the epilogue's sign extension.

agbcc, old_agbcc and `-fprologue-bugfix` tied on the first rewrite (2270), so the profile was not the cause.

**From the old best by steps** (decomp-repair #7899): `thumb_staged_halfword_compare_signed_locals` 1065,
`halfword_product_shift_pair_signed_local` 865, `thumb_neighbour_key_reads_as_record_rows` 820,
`masked_in_place_copy_own_halfword_local` 130, `halfword_absolute_value_staged_signed_locals` 30, `arm_private_rename` 0.
The same record spelled as a cast to a two-dimensional halfword array, `((u16 (*)[8])base)[i][4]`, is other code: 2245 for 820.
A greedy chain over all families takes `thumb_register_transcription` first (540) and stops at 50.
