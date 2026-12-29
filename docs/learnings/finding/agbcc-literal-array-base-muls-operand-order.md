---
title: agbcc: an array at a literal address multiplies the other way round (muls operands)
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A GBA element address with a 0x5C stride: the target has `movs r1, #0x5C; muls r1, r0, r1; ldr r0, =0x020095A0`,
while m2c's `t = 0x5C * arg0; p = t + 0x020095A0;` gives `muls r0, r1, r0`. agbcc `-mthumb-interwork -O2`.

The source change, and the measured result before and after (scores, the judge used):

`extern struct { u8 bytes_[0x5C]; } D_020095A0[]; p = (void *) &D_020095A0[arg0];` (the app's judge). Five functions
of one game: one 15 -> 0; four lost the same 15 points, and reached 0 with the changes below. decomp-repair
`thumb_scaled_record_address_as_extern_element`.

In the same functions: `0xFFFFE07F & p->h` in one statement pools only `0xE07F` (200 points); a word local that takes
the halfword and is then anded by a word mask keeps the whole word, 215 -> 0 (`thumb_halfword_field_clear_mask_first`).
A sign bit merged into a byte, `(((u32) ~y >> 31) << 5)`, is a bit-field store of `(u32) ~y >> 31`, 55 -> 0
(`thumb_sign_bit_insert_bitfield`).

Failed experiments that would otherwise be repeated:

Constant-first and base-first products, a product local, `t = arg0; t *= 0x5C;`, casts, and the literal cast to a record
pointer (`&((T *) 0x020095A0)[arg0]`) all stay at `muls r0, r1, r0`. For the mask: `&= ~0x1F80`, `(s32)` casts and a
word mask anded in place (`int m = -0x1F81; p->h = m & p->h;`) score 60 to 200. `p->f = y >= 0;` for the sign bit
scores 925.

What is controlled evidence and what is one function:

The operand order was measured with one source change at a time on one function, and the same change removed the same 15
points on four others. Why the symbol and the literal differ inside agbcc was not traced in its source (not known).
