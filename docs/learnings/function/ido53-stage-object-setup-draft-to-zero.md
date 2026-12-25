---
title: An N64 stage object set-up from m2c's draft to 0, byte flags stored unsigned beside a word argument of 1 (IDO 5.3 -O2)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 194-instruction set-up (`func_802F7444`, aero-fighters-assaul): field stores, a byte loop (`andi $t9, $v0, 0xFF; slti; bnez; or $v0, $t9`),
an eight-case jump table, four nine-argument calls with stack arguments, a seven-word float table copied through `$at`. It was filed
under IDO 7.1 with a best of 2985; the copy through `$at` says IDO 5.3.

The library alone, from m2c's untouched draft (the app's judge, under 5.3; four new rules in decomp-repair #5660):

| step | score |
|---|---|
| draft | 6071 |
| `symbol_block_copy` | 1763 |
| `block_copied_table_float_element_argument` | 1305 |
| `statement_slide` (`f4 = arg1` above `f0 = 0.0f`) | 1245 |
| `v = 0; while (v < 9) { ..; v++; }` with a `u8` (`m2c_copied_byte_counter_do_while_while`) | 1015 |
| the flags' `= 1` through `u8 *` (`ido_byte_flag_one_store_unsigned`) | 735 |
| `sp74 = G;` first and the call's arguments made from it (`ido_global_frame_copy_first_read_back`) | 347 |
| `switch (p->state)`, no local (`m2c_switch_byte_field_local_inline`) | 9 |
| `unread_spill_copies_all` | 7 |
| `ido_sp_frame_gaps` (four unread words above the table) | 0 |

By hand, from a typed rewrite: 1851 at the first compile, 765 with the global in the declarations and the frame's five unread words,
180 with the flags `u8`, 0 with the loop as a `while` and the two stores swapped.

- **A constant 1 is kept apart by type.** With `s8` flags the `1` passed as a word argument is the flags' own constant (`sw $s1, 0x1C($sp)`);
  with `u8` flags the argument loads its own (`addiu $t5, $zero, 1; sw $t5`), as the target does. The missing `addiu` shifts every `$tN` after it.
- **The loop's line numbers matter.** `for (i = 0; i < 9; i++) p->f[i] = 1;`, on one line or three, puts the store in the branch's delay slot
  (180); `i++;` on a line of its own, in a `while` or a `do`, gives `sb; bnez; or` (60 with the rest exact but two stores).
- `ido_sp_frame_gaps` makes the frame too large (7) while an unread `spXX` copy is still declared; drop that copy first.
