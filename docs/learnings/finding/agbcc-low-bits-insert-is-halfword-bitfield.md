---
title: agbcc: a byte's low-bit insert with 3 and -4 in registers is a u16 bit-field store
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-28
---

A 77-instruction GBA setter calls a helper that returns the address of a background control register, four times, and
writes the low two bits (the priority) each time. The target keeps `3` in `r10`, copies it to a low register before
every `ands` (`mov r2, r10; mov r1, r10; ands r4, r1`), loads the byte with `ldrb`, and builds the other mask with
`movs r5, #4; negs r5, r5`.

m2c writes `*p = (-4 & *p) | (arg0 & 3);` through a `u8 *`: 1940. Holding the mask in a local reached 225, and more
than 20 spellings of the masks, widths and locals stopped there: with the mask in a variable the compiler ands with
that register directly, and the copy the target makes before the first `ands` never appears.

The source is a store to a bit-field whose unit is a halfword, `f(0)->priority = arg0;` with `u16 priority : 2;` first
in the record: 0 at the first compile. agbcc narrows the access to the byte, so `ldrb`/`strb` do not say the field's
unit is a byte. The unit still shows in the registers:

- `u16 priority : 2` (and a cast to a two-member `u16` record at each store): 0;
- `u8 priority : 2`: 170, no copy of the mask before the first `ands`;
- `u32 priority : 2`: 0 too, so the target rules out the byte unit and does not tell a halfword from a word;
- the `u16` field with `& 3` on the value: 170;
- the `u16` field under old_agbcc: 200.

**Rule.** Low bits inserted through a pointer with `-4` built by `movs; negs` and `3` copied from a high register: write
the hardware register's record with `u16` bit-fields before trying mask locals. decomp-repair
`thumb_low_bits_insert_halfword_bitfield` (from m2c's draft) and `thumb_low_bits_insert_mask_local_halfword_bitfield`
(from the mask-local form) each give it in one child. One function; not a controlled compiler test.
