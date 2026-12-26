---
title: kmc flag word one statement per mask
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: controlled
date: 2026-12-26
---

A 140-instruction reset that clears 17 bits of a global flag word and then zeroes some thirty globals. The target has an
`and` for every bit, each mask in a register of its own (`addiu $v1, $zero, -0x9; and $v0, $v0, $v1`, the wide ones built by
`lui; ori` ahead of the load). KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`, the app's judge.

- One statement a flag, `G &= ~8; G &= ~4; ..`: 0. m2c's single expression, `G = (((G & ~1 & ~8) | 0x780) & ~0x800) & 0xFFFEFFFF ..`,
  is 4050 in the otherwise finished source: the front end folds masks that follow each other. The neighbouring bits set together
  may stay one `G |= 0x780;`.
- A global stored `0xFFFF` is `u16` when the target has `ori $v0, $zero, 0xFFFF`; `s16` gives `addiu $v0, $zero, -1` (200).
- m2c dropped the first argument of a call whose `$a0` still held the parameter, and passed two of the masks left in `$a1`/`$a2`
  (705): the callee's matched C says what it takes.

decomp-repair `flag_word_masks_as_statements` (#6798) reads chains of any length: the draft goes 4420 -> 905 in one step, then
`callee_arity_trim`, `field_width` and `m2c_refinement` to 0. Splitting one operand at a time (`compound_operand_split`) gains
300 a step and ran out of the search's cap.
