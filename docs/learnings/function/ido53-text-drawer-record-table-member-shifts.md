---
title: IDO 5.3 text drawer - a record table's stride is shifts through a member subscript, `multu` through a byte sum
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 142-instruction N64 text drawer: it takes a queue record `T[count]` (0x4C bytes), stores position, colour and scale,
then loops over the string and stores one halfword a character in the record (`T[count].glyphs[i]`), -2 for a missing
one, -1 at the end. The saved best was 5186 under ido-7.1, after 64 attempts; several notes said to build the `0x4C`
product by hand as shifts.

The function is ido-5.3. Typed source from the target scored 4365 at the first compile there (5730 under ido-7.1), and 0
with the steps below (905 under ido-7.1). Scores are the isolated judge's; the app then recorded the match.

- **The stride.** The target has `sll; addu; sll; subu; sll` at each use. `&T + (count * 0x4C) + (i * 2)` gives `multu` by a
  `0x4C` kept in a saved register, so one more `$sN` and a frame of 0x40 instead of 0x38. A record subscript with a halfword
  array member, `T[count].h[i]`, gives the shifts. Don't write the shifts by hand.
- **`y` stepped in the parameter, before the record.** `addu $a1, $a1, $t4; subu $a1, $t5, $a1; sw $a1`: `y += (s32) (h * G);
  y = 0xF0 - y;`, then the record's fields. As one expression in place, `y = 0xF0 - (y + ..)`, it is 520.
- **One load of a float global.** `lwc1 $fv0, %lo(G)` once, then `mul.s` and later `swc1 $fv0`: with every field written
  through `T[count].f` the global is not loaded again; through a record pointer local it is (1235) unless the global
  is read into an `f32` local first (0).
- **Store order.** `scaleX` before `scaleY`, though the `swc1`s come out the other way round (60 when exchanged).

Failed on the otherwise finished source: the table as byte rows `u8 T[][0x4C]`, as word rows, or as a byte array with the
product written out all keep `multu` (4225); a cast `((Rec *) &T)[count]` at every use of a scalar extern gives the
shifts, but the last two statements no longer share the element's address (1175). The extern has to be declared as the
array of records.

From m2c's untouched draft: 8180 -> 0 with `prove_chain.py`, by the rules `ido_stored_difference_through_parameter`,
`ido_float_global_product_and_stored_local`, `m2c_guarded_byte_cursor_and_offset_for` and
`m2c_unknown_table_halfword_row_member` (decomp-repair #5844) and `independent_statement_swap`.

The ablations above are controlled (one aspect undone on the exact source); that uopt shares the `0x4C` constant and so
picks `multu` is a hypothesis read from the output. All of it is one function.
