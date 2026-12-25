---
title: A text editor's key handler under GCC 3.0: a dropped callee result, a buffer symbol, an error arm first
kind: function
compiler: GCC 3.0 arm-elf -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function looked like: 358 Thumb instructions, flag tests on a halfword member, then a `switch` through a jump table
(`subs r0, #0x21; cmp r0, #0x16; bhi; ldr r2; lsls r3, r0, #2; ldr r3, [r3, r2]; mov pc, r3`) whose arms redraw or save. The
saved best was m2c's draft, 16480. Its sibling of 218 instructions was exact at the first compile of the same C, cut down.

Typed from the target (one record for the global's members, `switch (key)` on the value itself, `return K;` in the arms) it
was 2085 at the first compile. All scores are the isolated judge's; the app recorded 0 for both functions.

- **An empty case.** m2c drops the case whose table entry is the label after the switch. Without it GCC has too few labels
  and emits a compare tree. Added alone to the draft: 16480 -> 9550.
- **A callee that returns a value nobody reads.** The target sets `movs r1, #0` before `movs r0, #0` (or `adds r0, r4, #0`)
  at each `bl` of one callee, ours the other way round. Its matched C returns the old bank, so the prototype is `s32`, not
  `void`: 150 -> 0 undone alone. Look at the callee's matched C before touching any order-only row at a call.
- **A fixed buffer passed to two calls is a symbol.** `(u8 *) 0x02010030` twice: the pool load of the saved register sits two
  calls too early, because the second scheduler lifts an integer constant over a `bl`. With `extern u8 D_02010030[];` the
  load is a memory read to it and stays put: 280 -> 0.
- **The error arm first.** `if (n > 0) { work; return K; } report(n); return E;` and `if (n <= 0) { report(n); return E; }
  work; return K;` give the same branches, but in the first cse carries a member offset (`movs r3, #0x98; lsls r3, r3, #1`)
  from the call's arguments into the work. The target builds it again: 2185 -> 0.
- **One local per arm.** Two arms each held a bank number in one shared `bank`, and `bank = (f() + 1) & 3` in one of them came out
  as `adds r4, r0, #1` where the target copies first (`adds r4, r0, #0; movs r3, #3; adds r4, #1; ands r4, r3`): 1080. With a
  local of its own for each arm the same expression is exact (0). The match recorded in the app keeps the shared local and
  spells the sum in three statements (`bank = f(); bank++; bank &= 3;`), which is exact too.

From the typed C with all four undone the library gets there alone, 2085 -> 1320 -> 1230 -> 150 -> 0:
`thumb_positive_result_work_after_error_return` and `thumb_buffer_literal_arguments_as_symbol` (new rules, decomp-repair #5927),
then `split_integer_phase` and `thumb_callee_returns_word_first_argument_last`.

What failed: `-fno-gcse` (6680), the fixed global read as `*(T **) 0x03001C3C` instead of a symbol (5705), the repeated
redraw calls as a `static inline` or a macro (no change).

One function each; the copies of both in the ROM's second half are cut in pieces there and wait for a join.
