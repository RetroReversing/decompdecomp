---
title: A GBA collision loop at 1480 for many attempts was a plain for over list[i], with a neighbour's records
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What the function looked like: 270 instructions, a loop over 0xB4-byte objects that tests each against the camera's box, calls a hit
test and gives out points. The saved best kept m2c's element pointer, copies of the globals' addresses and staged constants. Earlier
attempts at it moved register rows only (a global's address kept in `r10` in the target, loaded again from the pool in ours).

The source change, and the result in the app's judge: 1480 to 0 in three compiles of one typed rewrite.

- Every access is `list[i].member`, with no element pointer. The target's repeated `movs r0, #0xB4; muls r0, r6; adds r4, r0, r5` after a
  join is that subscript worked out again, not a pointer the source sets twice.
- The camera's fields are members of one record symbol, and the separate pool word 0x240 bytes after it is that record's member too
  (`D_X.p240->id`): agbcc folds a far member's offset into the symbol. The address in `r10` then came by itself.
- `s32 sp[3]` read at byte 8 is `typedef struct { s32 x; s32 y; u8 hit; } Hit;`.
- The control byte's two-bit field, `ldrb; lsls #0x1A; lsrs #0x1E; cmp`: `u8` fields 7245, `u32` fields in a one-word record 400, and 0 with
  a second word after them, or with the one-word record packed (the form that was saved).

Failed experiments that would otherwise be repeated:

- `u16` fields, a `u32` cast on a `u8` field, and `u8` fields in a longer record: all 7245, the mask test.
- `u8` fields read through a `static inline u8` getter: 400.
- old_agbcc: 540 where agbcc gives 400 (the table row's index is loaded in another order).

What is controlled evidence and what is one function: one exact function; the record's declaration was the only change between 7245, 400 and 0.
decomp-repair #7906 extends `thumb_halfword_bit_field_units_as_words` to a one-word `u32` record. See also
agbcc-word-unit-bit-field-tests-shift-the-byte.
