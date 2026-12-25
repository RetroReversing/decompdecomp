---
title: A chunked file loader: tags as a switch in label order, an unrolled fix-up loop, and a count kept in its home
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul (ido-5.3 with the same flags is exact too)
evidence: verified
date: 2026-12-25
---

A 155-instruction N64 font loader: it reads tagged chunks (`STRG`, `FRMT`, `BITM`, `IMAG`) into a record, then turns
the image number in every bitmap record into the image's pointer. m2c's untouched draft scores 18214 and the
autopilot's best was 13076.

What the target shows, and the source it means:

- The four tags in `$s3`..`$s6`, tested `beq, beq, beq, bne` in ascending order inside a loop: a `switch` in
  `while ((tag = read(..)) != 0)`. The tests are sorted by value whatever the source order, the arms are not: the arm
  after the `bne` is written first, the others follow in the order of their labels. Arms in the order of the tests: 1210;
  in the order of the labels: 0.
- `andi $v0, n, 3`, a one-record loop, then a loop of four: one plain `for` over the records, unrolled by IDO. Writing
  it back alone took the draft from 18214 to 2153.
- `lw $fp, 0x54($sp)` before the loop and `sw $fp, 0x54($sp)` after it: one local set in an arm of the loop, not two.
  The count is read uninitialised when a file has no bitmap chunk; the game's source has that fault too, and no initial
  value may be added.
- The last rows are operand order: the image array read by subscript (`font->image[k]`, or `((s32 *) (p + 0x10))[k]`)
  puts the base first in the `addu`, a byte sum the index; the global table of file addresses by subscript likewise.

The first source written by hand with the SDK's bitmap record and the switch in the wrong arm order was 1210, the
second 0. `prove_chain.py` from the untouched draft, one run: `m2c_unrolled_record_word_rows_for` 2153,
`m2c_tag_loop_four_case_ladder_while_switch` 677, `m2c_loop_register_home_copies_one_local` 60,
`m2c_field_scaled_add_to_array_index` 35, `ido_sp_declaration_order` 17, `scalar_global_array_view` 2, then
`m2c_stored_call_result_passed_from_member` with `ido_sp_declaration_order` 0 (the two only pay together: three locals
for call results held the frame 0x10 too large).

What did not work: a cursor local for the record in the fix-up loop (`q = &rows[i]`) scored 960 to 1125 where the
subscript gave 40.

Evidence: one exact function. The home rule was tried on the game's other drafts: 462 -> 3670 on a matched function
whose copy back is inside the loop, around a call, so it now asks for the copy after the loop's end (then 10093 -> 10020 and
22099 -> 22369 on the two matched drafts it still fits).
