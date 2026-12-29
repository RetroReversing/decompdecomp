---
title: agbcc: mask chains on two adjacent bytes are interleaved two-bit field stores
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 72-instruction GBA sprite helper updates two adjacent bytes of a global record, `agbcc -mthumb-interwork -O2`. The
target reads the first byte before it builds the mask, holds the masked value while the second byte is updated, and
finishes the first byte last: `ldrb r0, [r3]; movs r4, #4; negs r4, r4; adds r2, r4, #0; ands r2, r0; ldrb r1, [r3, #1];
movs r0, #0x31; negs r0, r0; ands r0, r1; ands r0, r4; ... orrs r0, r1; strb r0, [r3, #1]; movs r0, #0x3f; ands r2, r0;
strb r2, [r3]`. m2c writes one chain a byte: `p[1] = (u8) ((-0x31 & p[1] & ~3) | 1); p[0] = (u8) (-4 & p[0] & 0x3F);`.

The source is four stores to two-bit fields of a `u16` record, in this order: bits 0-1 = 0, bits 12-13 = 0,
bits 8-9 = 1, bits 6-7 = 0. m2c's two statements scored 2716, the searched best 60 and the field stores 0 (isolated
judge, then the app). Only one `strb` a byte is left in the output. The order of the stores shows in the target: bytes
are loaded in the order of their first field store, masks applied in store order, and the `strb`s come in the order of
each byte's last field store. So a masked byte held in a register across another byte's whole update, with a second mask
applied just before its `strb`, says bit-fields.

Failed experiments that would otherwise be repeated: the other orders of the same four stores tried (265 with bits 12-13
first, 610, 1456 to 2001); every hand order of the masks, the byte loaded into a local first (390, 585). The field's
unit (`u8`, `u16`, `u32`) and an extern record against a cast address made no difference: all 0.

Repair: `rule:thumb_adjacent_byte_mask_chains_two_bit_fields` (decomp-repair #7888) makes the matching child from both
forms. Chains with other masks or other bytes are on the repair list.

One function: these four fields and their order.
