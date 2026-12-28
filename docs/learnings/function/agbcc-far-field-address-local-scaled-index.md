---
title: a far field's address in a local lets an index-first sum keep the index's register
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

A 53-instruction GBA script command: it picks a halfword in one of two tables, ORs in a byte, clamps the result and
stores it back. One arm makes the address from a field past `ldr`'s reach and a scaled index: `ldr r0, [r0]; adds r0,
#0xC8; lsls r1, r2, #6; ldr r0, [r0]; adds r1, r1, r0; adds r3, r1, #0; subs r3, #0xCC`. m2c's draft reads the field
inside the sum, `p = (M2C_FIELD(*(s32 *)G, s32 *, 0xC8) + (i << 6)) - 0xCC;`, and keeps the halfword in a local.

The source change, from the saved best (55, eleven register rows), scored by the app's judge:
- The halfword read again as `*p` at both uses, no local: 10 (`reload_temp_inline` makes it). Left: `adds r0, r0, r1`
  for `adds r1, r1, r0`, and the copy after it.
- Then `u8 *q = *(u8 **)G + 0xC8; p = (i << 6) + *(s32 *)q - 0xCC;`: 0. Rule
  `thumb_scaled_index_plus_far_field_address_local` (decomp-repair #7838) writes it as one child.
The matched function just before it has the same address code. Its C with the clamp added was exact at the first compile.

What did not help, from the 10: the index first with the field still read inline, 60 (with or without a cast or a local
for the shift or the sum); the field's address in a local with the index second, 10. The address change without the
halfword's: 395 for the full form.

`old_agbcc -mthumb-interwork -O2` and `agbcc -mthumb-interwork -O2 -fprologue-bugfix` give the same bytes for this C.
One function; why the address local holds the order was not traced in the compiler's dumps.
