---
title: A mission select loop from the target, and the named steps that take m2c's draft to the same C (KMC GCC 2.7.2 -O2)
kind: function
compiler: KMC GCC 2.7.2 -O2 -G0 -mips3 -mgp32 -mfp32
evidence: verified
date: 2026-12-26
---

**What the function looked like.** 383 instructions: a loop that loads a page, an inner loop that reads the pad until a
byte flag in the frame is set, a table of 20-byte records with a sub-table each. The saved best (30356) was a damaged
draft: it lacked the `andi 0xE0` test of the search loop, one arm of the button ladder and the jump into the leaving
block, all of which m2c's own output has. Tuning it could not have worked.

**The source.** Written once from the target with the records and prototypes of the function it calls: 1917. Then

- the wrapped step in place of a `static inline s16 wrap(s16 v, u16 n)`, and the step's local `s16`: 40. The callee
  returns `s8`; `sll 24; beqz; sra $s1` in the slot is the `s16` local. As `s8` 1382, as `s32` 212.
- `sel > f(list)`, not `f(list) < sel`: 0. The comparison's operand order decides which side is sign-extended first.

Undone one at a time in the finished source: the sum above the search loop and again at its end, as m2c rotates it, 2102;
the open-coded "buttons released" test 830; `slt; negu; and` written as the mask 70 (`t < n ? t : 0`, or the index
stepped in place, are both 0); a word level flag 1025; `do`/`while` for the `for` loops, or an `if` for `?:`, still 0.

**From m2c's draft.** With its globals typed by hand, m2c's own output (30117) reaches 0 by a named chain of sixteen
library steps, six of them new in decomp-repair #7341: `m2c_join_masked_flag_tested_in_place`,
`m2c_shifted_halfword_counter_table_call_for`, `m2c_guarded_clear_u8_inline_predicate`, `goto_draft_restructured` (26624),
`typed_record_loops` (11612), `else_if_head_invert` twice (5617), `m2c_wrap_mask_ternary_keeps_sum`,
`relational_operand_mirror` twice, `signed_byte_step_result_s16_local`, `m2c_rotated_leading_sum_do_while` (2970),
`loop_guard_tail_break_else_arm`, `guarded_endless_loop_flag_exit_while` (400), `typed_draft` (10),
`call_result_one_local` (0).

**What failed.** The greedy chain over all families stood at 6060 after 6,000 variants from the same draft. It took
`typed_record_loops` first, which reads m2c's byte offset `(v >> 0xE) + &D` as a record pitch of 0x10, and later a
`volatile` extern. The two steps that make the rest possible, the join flag tested in place and the exit test turned
round before the loop becomes a `while`, do not change the score. A jump to the function's tail below the outer loop
is worth nothing (2700); the tail written in the leaving arm with a `return` is 1010.

**Evidence.** The isolated judge, and the app for the final source. One function.
