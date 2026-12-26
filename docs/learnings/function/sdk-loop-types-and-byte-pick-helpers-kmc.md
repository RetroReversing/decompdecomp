---
title: a struct member store keeps a global count hoisted, a byte-returning inline pick keeps its branch, and a message loop's first case (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

Three N64 functions, all `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, scores from the app's judge.

**A store to a structure member does not alias a scalar global (32 instructions, 740 -> 0).** A loop over a global table
of records tests a global count and stores two words in each record. Through `*(s32 *)(p + K) = x` the count is read
again on each pass (480); through a member of the record type it is hoisted, as in the target. The rest is the plain
`for (; i < COUNT; i++, e++)` with members counted from the record's start (GCC makes the biased cursor m2c shows).
Offsets rebased alone 1340, the loop alone 1030, both 155. From m2c's draft: 1745 -> 0 in one child of the
decomp-repair rule `m2c_member_cursor_word_counter_record_for`.

**An inline pick must return a byte (119 instructions, 745 -> 0).** `r = 2; if (!(a & b)) { r = 0; }` in place, or in
a `static inline s32` helper, becomes arithmetic on the flag (`sll $v0, $v0, 1`). A `static inline s8` (or `u8`) helper
that returns 2 or 0 keeps the target's `bnez; li 2; move zero` (70; 55 with the outer test as `if`/`else`; 0 with the
double constants as literals). `goto` and `else` spellings without the helper: 780. Rule:
`nested_range_flag_pick_inline_helper`.

**The first case of a message loop decides a hoist (80 instructions, 750 -> 0).** This is the audio manager thread of
libultra's `audiomgr.c`: an unsigned frame count `% 3`, a retrace case, a pre-NMI case and a quit case. With the working
case written last, loop.c keeps the quit constant in a saved register (827); written first, or anywhere before the quit case,
0. The searched best had the count as `u8`, which scored better (300) and was another program. `while` against `do`,
a word switch value and an array subscript changed nothing. Rule: `message_loop_unsigned_ring_slot_first_case`.
