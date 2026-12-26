---
title: A memory copy's count-downs test a copy of the old count, `while (n-- > 0)` on an unsigned count (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
families: countdown_while_step_in_test_above_zero, short_count_guard_word_loop_unnested
---

What the function (or case) looked like and the exact compiler and flags:

A 58-instruction N64 leaf that copies n bytes: a byte loop when source and destination are aligned differently, else a
byte step, a halfword step, a word loop and the tail. In both loops the target copies the count, steps it and tests the
copy (`addu $v1, $a2, $zero; addiu $a2, $a2, -1; sb ..; bnez $v1; addiu $a1, $a1, 1`), and the word loop's entry is
`addu $v0, $a3, $zero; beqz $v0; addiu $a3, $a3, -1`.

The source change, and the measured result before and after (scores, the judge used):

From the saved best (935, isolated judge):
1. `while (n != 0) { ..; n--; }` as `while (n-- > 0) { .. }`, both loops, `u32` counts: 935 -> 370.
2. the short-count guard on the halfword step alone, `if (n >= 2 && ((u32) dst & 2)) { .. } words = n >> 2;`, not around
   the word loop too: 370 -> 0 (alone 935 -> 840). The app recorded the match.

Failed experiments that would otherwise be repeated:

- `while (n--)`: 2045 in a plain rewrite whose only other difference from the match is this, 825 with only the byte loop
  left so. `n-- != 0` in a do-while: 1590. It decrements first and compares with a -1 kept in a register
  (`addiu $v0, $zero, -1; beq $a2, $v0`).

What is controlled evidence and what is one function:

The test's spelling was varied alone. The reason is in the compiler's source: fold-const.c rewrites a post-stepped value
compared `==` or `!=` with a constant as the pre-stepped one against the constant's neighbour ("Convert foo++ == CONST
into ++foo == CONST + INCR"), which is what a bare `while (n--)` is; `>` is not covered.
