---
title: "IDO 5.3 -O2 render-state emitter: the slots a function saves its registers in give each local's width and order"
kind: function
compiler: IDO 5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function looked like: `aero-fighters-assaul` `emitGfxStateDl`, 534 instructions, N64. It compares a wanted
flag word with the current one, writes display-list packets for each group of bits that changed, looks a texture up in a
table, picks a mode with a sparse switch of 16 constants, and adds two scroll steps. m2c's draft scores 16689 with the
fast judge under the profile above.

What the target shows, and the C that makes it:

- **A saved register's slot names the local.** `sw $t1, 0x50($sp)` beside a `jal` and `lw $t1, 0x50($sp)` after it: one
  local, whose home is that slot. `sh $ra, 0x72($sp)` with `lhu`: a `u16`. `sw $a2, 0x74($sp)` for what m2c calls a
  `u8`: a word (a `u8` costs 620 in the exact source). Declared from the highest slot to the lowest, with the locals
  that stay in registers in the holes, the frame is right at once (47 -> 0 in the typed source by order alone).
- **A mask into a second register and a move back** (`andi $a3, $t, 0xffff`, `or $ra, $a3, $zero`) is a `u16` local set
  from a wider value and read where an `s32` is wanted. IDO's uopt keeps the converted value as a value of its own, with
  a register and, across a call, a home. A `u16` read as `u32` makes no such value, so the callee's parameter type
  matters: `f(u32, ..)` against `f(s32, ..)` was part of the largest step here.
- **Two compared flag words, both unsigned.** With one `s32` and one `u32` the constant of the test and the constant of
  the assignment are two values and take two registers. All four words `u32`: the constants are shared (all `s32`: 1325).
- **The switch.** `switch (mask & flags)` with the arms in the order of the target's blocks. m2c gives the binary search
  as nested `if`s with two gotos; the switch alone is 16689 -> 11904.
- **A masked bit tested much later** (`if (flags & 0x80000000)`) stays in the condition. uopt computes it early by itself
  and saves it in a slot below the locals; a declared local for it adds a word to the frame (56 rows of stack offsets).
- **A message call's third and fourth arguments** that m2c takes from registers still holding older values are not
  arguments: the block before the `jal` never sets `$a2` or `$a3` (3820 when left in).

Measured, typed source, same judge: first compile 8788; the flag shadow global `u32` 7113; the flag locals `u32` and the
callee's parameter `s32` 505; the operands of one `!=` exchanged 0. From m2c's draft with the switch restored, rules
alone: 11904 -> 0 (the switch itself is on the repair list, 1798176583-78f8). The rules are in the decomp-repair pull request RetroReversing/decomp-repair#5745; the ones that carried it are
`m2c_saved_webs_named_by_home`, `m2c_saved_local_takes_home_type`, `halfword_argument_callee_s32` (8324 -> 2554),
`halfword_stored_word_global_unsigned` (2554 -> 677), then `memory_equality_operand_swap` (563 -> 50),
`m2c_masked_bit_slot_tested_in_place` and `ido_sp_declaration_order`.

What did not help: moving `& 0xFFFF` around the halfword copies while the local was an `s32`, and reading the scores one
step at a time: typing the slots by their widths raises the score twice (12351 -> 12361, 6468 -> 8588) before the callee's
parameter type makes them pay.

What is controlled evidence and what is one function: each cost in brackets is the exact source with that one thing
undone. The rules were measured on this function; how many other drafts each one rewrites is in the pull request.
