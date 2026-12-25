---
title: IDO 5.3 -O2: a loader's u64 fields need their masks for the temporaries, its last-pass tests are `i == n - 1`, its halfword members are s16
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 361-instruction N64 loader of a tiled image (`aero-fighters-assaul` at 0x80227458): four 4-byte reads into a `u64`, each split into
two halfwords, a 0x18-byte header filled from them, the pixels, then a nested loop over rows and columns of 16-byte tile
records. Recorded as ido-7.1 with a best of 14470. The target moves a quotient through a fresh temporary
(`sra $t9; move $a2, $t9; move $a0, $t9`): ido-5.3. The first typed C scored 5361 there and 14461 under 7.1.

The source change, and the measured result before and after (scores, `fast_judge` under ido-5.3):

| Edit, in this order | Score |
|---|---|
| typed records, `bits >>= 32; a = (bits & 0xFFFF0000) >> 16; b = bits & 0xFFFF;` for the calls of `__ull_rshift`, one nested `for` | 5361 |
| the records' halfword members `s16` where the locals are `u16` | 5104 |
| `x == columns - 1` for `columns == x + 1`, both loops | 571 |
| the size of the pixels in a local passed to both calls | 417 |
| the two 0/1 flags as `u8` declared after the `u16` locals, the size held in the inner loop's counter | 395 (registers only) |
| `a = (u32) (((bits & 0xFFFF0000) >> 16) & 0xFFFF) & 0xFFFF; b = (u32) bits & 0xFFFF;` | 0 |

- **`n == i + 1` against `i == n - 1`:** when the loop also computes `n - 1`, uopt turns the first into a compare with the shared
  `n - 1` and hoists it; the second comes out as the target's `addiu $t6, $a2, 1; bne $t0, $t6`, with `n - 1` computed apart.
  m2c writes the first, because that is what the target shows.
- **`u16` local, `s16` member:** the value stored is the widened one the arithmetic uses, one register. With a `u16` member there are
  two values of the same field, one saved apart, and the header's loads are scheduled together instead of one before each store.
- **The masks** leave no instruction, but each takes a temporary, and the ring `$t6..$t9` is what is left when all else is right.
  Consumption by form, for one field: a bare shift 0, `(u32) (..) & 0xFFFF` 1, the 64-bit `(..) & 0xFFFF` 2, both 3. The last
  field shows the count alone, since nothing follows it; the reads before it also show the order.
- **Frame:** 5.3 gives a register local a home of its width. Seven `u16`, two `u8` beside them, `u64`, and seven words fill it exactly.
  Homes seen in the target: the `spXX` names and the slots the two loop bounds are spilled to.

Failed experiments that would otherwise be repeated:

- `y + 1 == rows` for `rows == y + 1`, the product's operands turned round, `columns - 1U`, a local for `columns - 1`: 5104 to 5111.
- The header's halfwords as one record local: the same code as separate locals.
- `u8` flags with a written `!= 0`: 3471, against 0 for `if (flag && ..)`.
- `(u32) (bits & 0xFFFF0000) >> 16` is a plain `srl`, no call (7130). `bits >> 16` loses the `and` (2282).
- `(bits & 0xFFFF) & 0xFFFF` for the low field is exact too; with a bare `bits` in all three (the high fields keeping their masks), 30.
- `T + ((i + y * n) * 0x10)` for the tile's address is strength-reduced to a stepped pointer (15955 against 8651 for a subscript).

From m2c's untouched draft, which does not compile: `m2c_u64_halves_shift_operator` 18955, then `prove_chain.py` with
`m2c_halfword_members_signed` 7960, `m2c_unrolled_pair_row_index_for` 5778, `ido_last_pass_test_bound_less_one` 2298,
`m2c_temps_written_in_place` 823, `unset_result_assigned_from_call` 49, all stack rows. The frame steps change little one at a time
and were applied in turn (`m2c_quotient_rounded_up_in_place`, `m2c_zero_member_reread_chain`,
`m2c_stored_call_result_passed_from_member`, `m2c_zero_one_flags_byte_truth_tested`, `ido_spilled_argument_in_loop_counter`,
`unread_spill_copies_all`, `unmentioned_scalar_locals_drop`: 48), then the declarations put in the order of the frame by hand: 0.
`ido_sp_declaration_order` has no child there (repair request 1798216598-fa32).
