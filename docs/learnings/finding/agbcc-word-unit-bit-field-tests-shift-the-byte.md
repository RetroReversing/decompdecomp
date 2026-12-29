---
title: agbcc: a multi-bit field tested as ldrb, lsls, lsrs is a u32 bit-field of a record of eight bytes or more
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What the functions looked like: GBA code that keeps a status record or a sprite's hardware attributes packed in bytes. m2c draws
its tests as `((u32) (p[1] << 0x1C) >> 0x1E) == 0` and its stores as masks (`movs r0, #0xD; negs r0, r0; ands r0, r1`,
`movs r0, #0x3F; ands`). Saved bests stood at 1285, 5185 and 8841.

The rule, one record tested and stored in one function, only its declaration changed:

| members | a field test compiles to |
| --- | --- |
| `u16 f:2` or `u8 f:2` | `ldrb r1; movs r0, #0xC; ands r0, r1; cmp` |
| `u32 f:2`, record of 4 bytes | `ldr` of the whole word, then the shifts |
| `u32 f:2`, record of 8 bytes or more | `ldrb r0; lsls r0, r0, #0x1C; lsrs r0, r0, #0x1E; cmp` (the target) |

A field that reaches the byte's top is one `lsrs r0, r0, #4`, and a test of the low bits one `lsls`. Stores are byte `ldrb; ands; orrs;
strb` with every declaration, so a function that only stores constants in fields does not say which unit it was (a variable's store
differs in registers for a byte unit: agbcc-byte-unit-bit-field-store-register). This is how the SDK declares
its sprite attributes: write such a record that way first. Write one member store a statement, in the order in which the bytes are first loaded; a
byte's one `strb` comes at its last field store.

Results in the app's judge, each a typed rewrite from the listing: 208 instructions 6820 -> 5315 (the unit) -> 0; 232 instructions
0 at the first compile; 478 instructions (a sprite put into the attribute buffer) 5767 at the first compile -> 0.
`-fprologue-bugfix` gives the same bytes; old_agbcc does not (3800, 485, 5235).

What the last steps were:

- A table read through a cast literal address is a typed extern (`extern Cost D_X[]; D_X[i].cost`): the symbol is loaded before the
  index. A member far into a record keeps its offset apart (`ldr r1, =D; movs r2, #0xC5; lsls r2, r2, #1; adds`) only when the
  record is a symbol; a literal base folds the sum into one pool word. 5315 -> 0, the table alone was worse.
- `o->f = v & 3;` and `o->f = v;` store the same value, but the written 3 has a register of its own: `movs r0, #3; ands r1, r0` where
  the field store's own 3 is kept in a saved register (`mov r4, r9; ands r1, r4`). Shape and size bits split from one byte as
  `d & 3` and `(d & 0xC) >> 2`: 5767 -> 3822; the mode's mask 265; the priority's 0.
- Three halfword tests, `s->sx != 0x100 || s->sy != 0x100 || s->angle != 0`, with `sy` and `angle` neighbours, compile to one `ldr` compared
  with 0x100: write the three tests.

decomp-repair #7895: `thumb_halfword_bit_field_units_as_words`, `thumb_literal_address_records_as_typed_externs`,
`thumb_bit_field_store_explicit_mask`. Going from a draft's masks and shifts to the record needs an analysis and is on the repair list.

Not matched: a fourth function (253 instructions) is exact but for a test whose result nothing uses (`ldrb; lsls; cmp; bne`, then
`ldsh` and `movs #1; negs`). An empty `if` leaves no instruction, so its source assigned something that is never used
(see agbcc-deleted-code-leaves-addresses-loads-and-registers).
