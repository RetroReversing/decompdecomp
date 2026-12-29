---
title: "agbcc: a minus one added as 0xFFFF is a u16 bit-field's value; a low bit set in the byte's register is a one-bit field"
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

Large GBA functions of 670 and 1462 instructions (`agbcc -mthumb-interwork -O2`), rewritten from the listing with typed
records. Each step below was undone alone in the finished source and judged against the game's linked bytes.

**The unit of a bit-field sets the width its value is computed in.** `a[3].hp = T[3].hp - 1 + g.rate;` with
`u8 hp:4` adds `#0xff`; the target had `ldr r5, =0xFFFF` and `adds r0, r0, r5`. Declaring the record's fields `u16 hp:4`
(same bits, same size) gives it: 3185 -> 0. The order counts too: `+ rate - 1` adds the constant last.

**`x.m |= 1;` on a byte member ors into the constant's register** (`ldrb r1`, `movs r0, #1`, `orrs r0, r1`). The target's
`ldrb r0, [r1, #1]`, `movs r1, #1`, `orrs r0, r1`, with a spilled pointer loaded again for the `strb`, is a store to a
one-bit field: 8270 -> 0.

**A scaled offset is a local of its own.** `top = o->top << 8; ... top = y + top;` shares one register or spill slot
between the offset and the sum. `dt = o->top << 8; ... top = y + dt;` for both offsets: 3556 -> 740. The 740 was
`out[count++] = edge;`, which the target had as `out[count] = edge; count++;`: 0.

Failed: `x.m = x.m | 1;` compiles the same as `|=`; casting the sum or the member to `u16` instead of changing the unit
scores 3385 to 3565; `old_agbcc` is worse on every version (6641 against 6081, 18645 against 9005).

decomprepair has them as `thumb_byte_bit_field_units_as_halfwords`, `thumb_low_bit_or_as_byte_bit_field`,
`thumb_shifted_offset_own_local` and the older `thumb_appended_index_step_apart`. The undone-step scores are controlled;
that the unit alone decides the constant's width was seen in one function.
