---
title: An N64 stage setup from m2c's draft to 0, fields past 0x8000 through a record, one float of a copied table (IDO 5.3 -O2)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 113-instruction stage setup (`func_802FEBD4`, aero-fighters-assaul): field stores, a row of one-argument loader calls,
then a seven-word float table copied to the stack and one element passed to a call. It was filed under IDO 7.1 with a
best of 2427. The copy through `$at` (`lw $at; sw $at`) says IDO 5.3.

The source change, and the measured result (the app's judge, from m2c's untouched draft under 5.3):

| step | score |
|---|---|
| draft | 9535 |
| the copy as one record assignment (`symbol_block_copy`) | 6896 |
| the parameter's raw offsets as members of one record (`struct_retype_raw_offsets`) | 4445 |
| `f(M2C_BITS_F32(49U))` and `f(arg2, 0x46)` are `f(49)`, `f(0x46)` (`m2c_single_integer_argument_float_guess`) | 743 |
| `rec->f14 + 0x6B8` on a word pointer stepped as bytes (`word_pointer_member_byte_argument`) | 593 |
| the array `f32 sp34[7]`, the element read into an f32 local, the prototype's f32 (`block_copied_table_float_element_argument`) | 138 |
| the pointer member read into a local before each store (`record_pointer_member_store_local`) | 0 |

The last four are JSON rules of decomp-repair #5629; every step improves alone.

- **Fields at 0x8000 and past must be record members.** `*(s8 *)(p + 0x9B28)` adds 0x8000 into a saved register shared
  by every such field (`ori $at, $zero, 0x8000; addu $s1, $a0, $at`), a larger frame: 2333. As `rec->f9B28`, nothing
  else changed: 0, with the target's `addiu $at, $a0, 0x7FFF; sb $zero, 0x1B29($at)` and `lui $at, 1; addu; swc1`.
  A best that writes `(p + 0x7FFF)[0x1B2A]` by hand is imitating that.
- A store's base in `$v0` where ours has a `$tN` is a pointer read into a local.

Failed experiments:

- The exact source under IDO 7.1 with the same flags: 70. The 7.1 best was tuned at -O3 with fences for nothing.
- `prove_chain.py --families all` before the rules: 3924 from the draft, 727 from 743.

A second function by the same steps, the rules unchanged: `func_802C6C84` (137 instructions, best 2548 filed under 7.1, 2478 the
same C under 5.3), from m2c's untouched draft under 5.3:

| step | score |
|---|---|
| draft | 9319 |
| `symbol_block_copy` | 6625 |
| `struct_retype_raw_offsets` | 4900 |
| the first two field stores in the other order (`statement_slide`) | 4270 |
| `m2c_single_integer_argument_float_guess` | 733 |
| `word_pointer_member_byte_argument` | 583 |
| `block_copied_table_float_element_argument` | 128 |
| `record_pointer_member_store_local` | 1 |
| one unread word above the table, the frame's last hole (`ido_sp_frame_gaps`) | 0 |

A score of 1 with one row (`addiu $v0, $sp, 0x30` against `0x34`, the frame size right) is that hole: declare the word above the table.

Two functions' evidence for the steps; a dozen matched functions of the game share the table-and-local ending.
