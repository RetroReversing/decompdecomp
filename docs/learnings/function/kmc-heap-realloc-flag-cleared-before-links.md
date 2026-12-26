---
title: a realloc with free inlined, the used flag cleared before the links are read
kind: function
compiler: KMC GCC 2.7.2 -O2 -mips3
evidence: verified
date: 2026-12-26
---

A 104-instruction N64 `realloc`: a used and link check, `malloc` + `memcpy` + the heap's `free` inlined, or a call that shrinks the
block. Typed source with the matched `free` pasted in as `static inline`: 415; the size parameter `u32` (`sltu`, not `slt`): 215.

The last four rows were one load: the target reads `prev` twice (`lw $v0, -0xc($s0)` for the check, `lw $a3, -0xc($s0)` after it),
ours moved the first value. `b->used = 0;` written before `next = b->next; prev = b->prev;` gives it, although the listing has the
`sb` after both loads: the store stands between the two reads for cse, and the scheduler then lifts the loads over it. 215 -> 0 (the
app's judge). The stand-alone `free` matched with the clear after the loads, so its own match does not show the order.

Failed: five spellings of the check and three of the header pointer with the clear after the loads (all 215).

From m2c's draft: 2885 -> 540 -> 215 -> 0 with decomp-repair's `m2c_flag_byte_size24_word_record`,
`m2c_result_copy_before_branches_dropped` and `member_clear_above_two_member_loads`. One function.
