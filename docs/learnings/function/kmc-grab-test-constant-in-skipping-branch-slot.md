---
title: KMC GCC grab test whose arms' index constant sits in the slot of the branch that skips the arm
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 181-instruction N64 test with three animation arms that share a tail. The saved best (3658) was a wrong program: in one
arm it set the index only on the way out, so the tail read it unset, and it passed a word too many to a rotate helper.

- `beqz $v0, out; addiu $v1, $zero, 2`: GCC filled the slot from the arm. The constant is the arm's first statement, not one
  before the `if` nor one on the skipped path. Moving all three gave 3658 -> 1380.
- `addiu $a1, $sp, 0x10; jal f; addiu $a2, $sp, 0x18` after a float in `$f12`: the call has three arguments. A word left in
  `$a0` is not one of them.
- `lw $s0, 4($s3)` and `lw $s4, 4($s1)` near the start: a local for each object's pointer, set side by side.
- a value stored by `if (z < 0) { m = 0x48; } else { m = 8; }` gives `bc1fl; li 8; li 0x48; sb`. As a ternary it is 400.
- `if (y > e + 20.0f || y < f) { return 0; }` in the inner block gives the target's compare and `bnez`: 0. The float test the
  other way round (`e + 20.0f < y`), or one `if (!(..) && y >= f) { .. }` round the body, is 270 with everything else the same.

decomp-repair: `skipped_arm_constant_into_taken_arm`, `stray_word_before_two_frame_addresses` and
`member_pointer_loaded_beside_its_twin` take the saved best to 1149, and library families from there to 0. One function, no
controlled test.
