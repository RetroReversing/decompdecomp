---
title: agbcc: a variable stored to a bit-field takes other registers when the field's unit is a byte
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

What it looked like: a 288-instruction GBA loop that fills spawn records from a level table (`item[i].kind = spawn[i].kind;`, both in
the first byte, two bits each), saved best 15925. A typed rewrite with nested `for` loops, records and extern tables scored 25 at the
first compile. The five rows left were the two field stores' registers:

    target                      u32 kind:2
    ldrb r0, [r2]               ldrb r1, [r2]
    mov  r1, sl    (the 3)      mov  r2, sl
    ands r1, r0                 ands r1, r2

The change: `u32 f0:2; u32 f2:2; u8 b1;` to `u8 f0:2; u8 f2:2; u8 b1;`. 25 -> 0 in the app's judge. So stores do tell the unit when the value
stored is a variable; a constant's store is the same with every unit.

Tried on the same source, one at a time: units `u16` and `s32` 25; a wider second field 25; casts of the value 25; the value written
`& 3` 3110 (the 3 gets a register of its own twice); the source member a `u8 kind:2` field itself 3115; signed source members 4000.

In the same session, a 418-instruction collision loop (17891 -> 0) with a `u32` record of 8 bytes for the tested fields. From the finished
source, one edit undone at a time:

- ROM addresses the object's id is compared with, written as integers: 2315 (`adds r0, #0xB4` makes one from the last, see
  agbcc-constant-ram-addresses-folded-by-move2add); `(s32) D_X` with `extern u8 D_X[];` loads each: 0.
- A member set by `c ? A : B`: 12295 (one more pool load before the test moves everything after it); an `if`/`else` with the store in each
  arm: 0.

Evidence: two functions, each measured by single edits; the compiler pass that picks the registers was not traced.
decomp-repair #7898: `thumb_word_bit_field_units_as_bytes`, `thumb_compared_rom_address_as_extern`. The ternary has a rule already
(`thumb_member_ternary_store_as_if_else`).
