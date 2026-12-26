---
title: A flag set from one compare and tested at once is an inline predicate that returns s8 (a stack pop)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 23-instruction pop of a halfword stack with an underflow check. The target makes the test's result in a register and tests
it again: `bgtz $v0, L; move $v0, $zero; li $v0, 1; L: beqz $v0, ..`. The saved best kept the flag with a `volatile` local (416).

Source: `static inline s8 empty(Stack *p) { if (p->n <= 0) return 1; return 0; }` and `if (empty(p)) error(..);`: 416 -> 0
(app's judge). Passing the count instead of the pointer is 0 too.

By form, all else equal: `s8` or `s16` return 0; `u8` or `u16` return 100; `s32` return 460, the same as the plain
`if (p->n <= 0)`. Also 460: a flag local of any width, `do { } while (0)` around either half, a statement expression with
an `s8` result, a cast of the call or of the compare, and an inline that returns the compare itself (`return p->n <= 0;`,
`s32`). `-fno-thread-jumps`, `-fno-cse-follow-jumps`, `-fno-rerun-cse-after-loop` and `-fno-expensive-optimizations` change nothing.

Here `u8` was not enough, where docs/learnings/finding/kmc-raised-flag-kept-by-byte-return.md (several compares, a word
local inside the predicate) needed `u8`: try both signs. The mechanism was not traced in the dumps.

decomp-repair rule `flag_test_through_byte_inline_predicate` (#6471): one child, 0, from the saved best, the plain form and an
m2c-style flag.
