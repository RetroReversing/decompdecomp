---
title: Pad-queue player: a u16 bit mask, a tested xor word, a record pointer in its own block and top-tested loops (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-25
---

A 259-instruction N64 function: while a ring buffer's head slot is ready, four controllers' halfwords are compared with
the last frame's (`lhu; lhu; xor; beqz`), and an inner loop over 16 bits sets or clears bits in a byte table and calls a
handler. All three loops test at the top and jump back with `j`; nine `$t` registers are saved around the one `jal`. The
saved best (m2c's draft, searched) was 3515 under `-mfp64`. The exact bytes need `-mfp32`, set for this function
only: the same C is 65 under `-mfp64`.

What matched it, scored with the app's judge under `-mfp32`, from C written plainly from the target:

- three `for`/`while` loops: 8255.
- the loops as `while (1) { if (!(c)) break; { .. } }` (the two inner ones 6387, all three 1987). A block after the test
  stops `expand_end_loop`'s scan, so the test stays at the top.
- `bit = 1 << j;` in a local, tested twice (`sllv; and` instead of `srav; andi 1`), and `u16 mask = 1 << i;` for the
  byte table: 310 (either alone 1287 and 1225). An `s32` mask leaves out the target's second copy (`addu $s1, $s2,
  $zero; nor $s3, $zero, $s1`) and is 1287, a `u8` one 1157: the copy is the halfword's extension, hoisted.
- `w = a[i][p] ^ a[i][h]; changed = w; if (w != 0)` with `s32 w` and `u16 changed`: 0. The copy inside the `if` is 75, a
  `u16 w` 370, one `u16` local for both 310.

Undoing one thing in the exact source:

- the global record's predicate (`if (p->a == 0) { p->t = now; ok = 1; } else { p->b = 1; ok = p->c != 0; }`) is exact as a
  `static inline` helper or with `Rec *p = &G;` in a block of its own around it; with `p` set in the enclosing block 295,
  in a `do { } while (0)` 625, by name without a pointer 1860.
- `G += (u32) ((f32) W * 16.666666f);` with an unsigned `W` must be one expression: a local for the product 1500, for
  the integer 1575, m2c's open ladder (`d = (f64) W; if (W < 0) { d += K; }`) 420.
- `u8 *q = TABLE + x - 0x200; *q |= mask;` for `TABLE[x - 0x200] |= mask;` at all four places 720 (GCC folds the literal
  into the symbol; the target has `addiu $v1, $a3, -0x200` first).

From the m2c-shaped best the same facts reach 0 too: ladder, table bytes and record block (3505 -> 2515), table
addresses by name and stale call arguments dropped (545), the ring's index read from the global instead of a local
(`T[G] = 0; .. G = (G + 1) % 62;`, 220), the search's fences dropped (145), the next index not staged in a word shared
with the bit (85), the xor word and the mask split into narrow locals as one step (15; each half alone 350 and 390).

One function. Which pass moves the table base out of the loop when the record pointer has its own block is not traced
(hypothesis: the block's end note). decomp-repair rules (#5586): `while_test_at_top`, `counter_bit_mask_u16_local`,
`repeated_counter_bit_test_local`, `xor_tested_word_halfword_copy`, `unsigned_word_scaled_float_added`,
`indexed_byte_update_offset_kept`, `global_record_pointer_own_block_diamond`, `ring_index_step_rereads_index`,
`ring_step_masked_index_reread`, `halfword_xor_and_bit_mask_locals_split`; and (#5616)
`scalar_global_pointer_reads_by_name`, `m2c_stale_argument_registers_dropped`,
`parameter_carried_by_register_local_by_name`, `two_table_address_locals_by_name_fence_opened`.
