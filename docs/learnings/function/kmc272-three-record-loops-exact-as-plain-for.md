---
title: Three small record loops exact at the first or second compile as plain for loops over typed records (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three functions of one N64 game had stood at 180, 180 and 190 after 14 to 18 attempts each on their searched bests. Written from the
target as a `for` loop over a typed record each was 0 within two compiles; the edits below are what the searches lacked.
Scores are the isolated judge's, and the app records all three as matched.

**A cache-ageing loop, 68 instructions (m2c's draft 2128, best 180).** The register starts at `records + 2` and the reads are at 0, 1, 2
and 6, so m2c writes a cursor at a member and a word counter masked at each use, stepped in every arm.

- `for (i = 0, p = pool->e; i < pool->n; i++, p++)`, `u16 i`, member offsets from the record's start: 0.
- The bias comes from strength reduction and is the first member the loop reads: with the arms in the other order
  (`if (p->b2 != 0)` first) the register started at `records + 3` and the score was 2550.
- Cursor left at the member: 2373. Counter left an `s32` with the masks: 414. `e[i]` in place of the pointer: 4425.
- From either start: decomp-repair rule `m2c_member_cursor_masked_counter_shared_step_for`.

**A free-slot search, 38 instructions (draft 1755, best 180/210).** 16 register rows, the parameter in `$a0` where the target copies it to `$a3`.

- `for (i = 0; e[i].a != 0; i++)` with an `s16 i`: 0, with or without a word copy of the index. The guarded do-while that steps the
  counter in each arm is 210, with or without the copy (180 with the search's two fences). The library's `typed_record_loops` already does this from the best.
- From m2c's draft that family stopped at 200: m2c had written the loop's `lhu` as `*(s32 *)((i * 0x14) + arg0)` though `arg0` is a `u16 *`.
  decomp-repair rules `m2c_element_first_member_word_read_pointee_width` (before it) and
  `typed_record_first_member_width_from_guard` (after it): 0.

**A sum over records a call hands back, 48 instructions (draft 430, best 190).** Only prologue rows: where `move $s0, $zero` sits among the saves.

- The counter's zero belongs behind the call that returns the count, though the target shows it before the call (430 -> 90), and the
  callee in the loop, whose result nobody reads, is `void` (90 -> 0). `void` alone changes nothing (430).
- The searched best's `t = arg0 << 16; f((s16)(t >> 16))` was a stand-in for the parameter: removing it alone 430, with both others 0.
- decomp-repair rule `counter_zero_after_count_call_void_loop_callee`; `unused_result_callee_void` has the second half alone.
- Why the unread result moves the zero was not traced (hypothesis: the result register it sets).
