---
title: A screen loader's sprite calls, block copies and palette swap, typed from the target and also from m2c's draft (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-25
---

An 831-instruction N64 function (`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`, no profile change): two
sprites on the stack, forty sprite set-up calls, five tests of the same table entry that each load a score block, a
0x2C0-byte copy inside one global, a 256-entry palette with red and blue exchanged, and seven 0x200-byte palette copies
(`or; andi 3; beqz`, an `lwl`/`lwr` loop and an `lw` loop each). The saved best stood at 27848 after 25 attempts.

Written from the target: 6200 at the first compile, 0 in the sixth round of edits. What decided it, with the score of the source without it:

- **Block copies are assignments of byte records**, `*(Palette *) dst[i] = *(Palette *) pic.data;`.
- **Seven call results kept in consecutive frame words** are a local array (or record). As seven locals GCC gives them
  saved registers (10294 -> 7145 from the draft).
- **A record method where one base serves two offsets.** `lui $s0; addiu $s0, %lo(G); addiu $a0, $s0, 0x2EE; ..; move $a0, $s0`
  is `static inline void load(State *s, void **rec) { copy(&s->saved, *rec, N); fix(s); }`. Straight, GCC folds the offset into
  `%lo(G + 0x2EE)` and subtracts. The caller passes the call's result and the helper reads through it: with the call
  inside the helper the address is set up before the `jal`. The block copy between two members is the same (6200 -> 2325 for
  both and the table accessor).
- **A table row read through an accessor in the subscript of a real array**, `order[index(state(&G))]`, at each of the five
  tests. `extern s32 order[]` matters: `((s32 *) &order)[..]` loads the row before the table's address (210).
- **The pixel swap in an inline function** with a `u16` argument and result: four `s32` fields, the 1-bit one copied to a `u16`
  result and the packed fields or-ed into it. One expression narrows the mask to `li -0x800` (2115 for 0);
  `return (b << 11) | .. | a;` leaves the result in another register (40).
- **The palette by subscript**, `p[i]`, not a stepped pointer: the pointer is then set up after the hoisted constant (60).

From m2c's untouched draft, in this order, every step an improvement (the isolated judge): 56143, `block_move_struct_assign`
22545, `m2c_alignment_tested_word_loops_memcpy` 22114, `m2c_word_access_halfword_cursor` 21559,
`m2c_passed_frame_record_unset_member` 10294, `m2c_frame_word_run_as_record` 7145, `rgba5551_swap_red_blue_inline` 6690,
`halfword_cursor_counted_loop_subscript` 6630, `symbol_member_call_then_symbol_call_inline_helper` 3830,
`symbol_block_copy_inline_helper` 2725, `symbol_offset_pointer_table_index_reread` 1375, `call_into_each_arm` 0. The rules are
decomp-repair #5675; the first and the last family were there before.

Two of the draft's errors are other programs, not shapes: a halfword cursor read and written as a word, and members of a
passed frame record read from locals nothing sets (`s32 sp2C;` beside `f(&sp10)`). Mend those before any register row.

One function is the evidence. The reasons given for GCC's choices come from the measurements; no compiler dump was read.
