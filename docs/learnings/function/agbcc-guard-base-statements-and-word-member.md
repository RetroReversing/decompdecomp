---
title: agbcc table bases as statements above a guard, and a word member drafted as u16 plus pad
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-25
---

A 98-instruction object scan with three calls (Army Men Advance, `sub_0801F148`), saved best 1845.

Each measured with the exact judge from the saved best:

- move `base = (u8 *)0x...; tbl = base + 0x18;` from above `if (i != n) {` to just inside it: 1845 -> 420 (the target
  loads the literal after the guard's branch);
- the object's member at offset 8, drafted `u16 m8; u16 pad2;`, is `s32 m8;` (the target reads it with `ldr`, adds,
  then cuts to 16 bits; passed straight to a `u16` parameter it still reads `ldrh`): alone 1445;
- both: 20. Then `constant_address_table_symbol` (10), `integer_pointer_sum` (5), `byte_pointer_sum_int_first` (0).

decomp-repair rules `thumb_guarded_loop_base_statements_sink` and `s32_word_member_from_u16_pad` (PR 5567) make the
first two edits. `thumb_loop_bases_into_guard` covers only bases set in their declarations. A hand rewrite in the
spelling of the matched neighbour `sub_0801F0CC` was exact at the first compile: read a matched neighbour first.

One function; the rules were checked on negative cases (base read after the loop, in the condition or between, the
literal loaded before the branch, a halfword read).
