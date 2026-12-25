---
title: IDO 5.3 -O2 model drawer, `i == n - 1` leaves the loop where `i + 1 == n` fills the continue's slot, and the next row is a subscript (m2c's draft to 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 217-instruction model drawer (`func_8022F490`, now `drawModelLodParts`, aero-fighters-assaul): it walks a part table,
loads one matrix a part (passed by value), draws the visible parts and pops as many matrices as the depth drops to the
next part. Filed under IDO 7.1 with a best of 8741; the matrix copies through `$at` say IDO 5.3.

**Typed from the target it was exact at the third compile** (650 -> 250 -> 0): a part record, a union matrix with a
64-bit member, `for` loops, one counter for the inner loops. The two edits after the first compile:

- `if ((mask & (1 << i)) || (part->flags & 1)) { visible = 0; } else { visible = 1; }`, not three arms (650 -> 250).
- The pops as `for (j = 0; j <= pops; j++)`, not `j < pops + 1` (250 -> 0): the target tests the count itself (`bltz`)
  and makes `pops + 1` after it.

**From m2c's untouched draft**, library steps only (the app's judge; the draft does not compile):

| step | score |
|---|---|
| `m2c_block_argument_by_value` | 5411 |
| `m2c_passed_matrix_translation_words` | 5411 |
| `m2c_goto_loop_last_pass_break_for` | 3691 |
| `m2c_record_rows_next_row_difference` | 3208 |
| `m2c_or_comma_one_flag_if_else` | 2566 |
| `m2c_word_table_entry_sum_locals_subscript` | 1871 |
| `masked_parameter_narrow` | 1432 |
| `global_packet_typed_postincrement` | 1137 |
| `parallel_block_local_merge`, then with `guarded_do_mid_step_for` | 1132 -> 897 |
| `m2c_record_row_address_argument_subscript` | 327 |
| `m2c_temps_written_in_place` | 13 |
| `parallel_block_local_merge` with `ido_sp_frame_gaps`, then `ido_sp_frame_gaps` | 8 -> 0 |

What decides it:

- **The loop's last-pass test.** On m2c's byte reads, `if (i + 1 == M2C_FIELD(p, u8 *, 4)) { break; }` shares its sum
  with the step, which lands in the `continue`'s branch slot (`addiu $s4, $s5, 1`) and moves every saved register: 1998.
  `if (i == M2C_FIELD(p, u8 *, 4) - 1)` gives 8. So does `i + 1 == p->n` with a record member. Turning the operands
  round, a cast, or `((u8 *) p)[4]` changes nothing (1998 each); `>=` gives 2098.
- **The next record is `[i + 1]`.** `F(row, u8 *, 6) - F(row, u8 *, 0x2A)` on 0x24-byte rows is
  `parts[i].depth - parts[i + 1].depth`. As byte sums IDO shares one address between the row pointer and the
  difference (3588 against 2848 for that edit alone).
- **Edits worse alone.** The inner loops as `for` (838 -> 1443) and the row address as a subscript in the call
  (838 -> 2239) pay only with one local for both pop counts (598, then 13).

The rules are decomp-repair #5714 and #5719. The chain needs `prove_chain.py --combine 10` for the two joint steps.
