---
title: A menu page loop: for (;;) with a break, one record array, the halved count in an s16 (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 178-instruction N64 menu page (lay the lines out, then draw a frame at a time until a button), `gcc-2.7.2-kmc -G0 -mips3
-mgp32 -mfp32 -O2`. Best 3467; a typed rewrite 730, then 0 in the app's judge.

- **The halved count is an `s16` local set before the first loop** (`half = n / 2;`, `y = (i - half) * 14 + 120`). `n / 2` in the loop:
  730. An `s32` local: 105. A `static inline` for the row or for the whole loop: 520 to 1502. The target's sign is two moves
  just before the loop, of the half and of the count.
- **The frame loop is `for (;;)` with a `break`**, the closing call written before the break and after the `if`. As `label: ... goto label;`
  the same statements give 1476: GCC hoists nothing out of a goto loop, and the target keeps `n > 0` and the constant 0x140 in saved registers.
- **Two halfword tables two bytes apart are one array of `{ u16 id; s16 y; }`.** With byte offsets the rest gives 2422, with records 0.
- m2c's `v = flag & 0xFF` and `w = n << 0x10`, computed again after each call, are delay-slot copies: test the parameters (110 -> 0).

decomp-repair `halfword_column_pair_record_array_loops`, `poll_goto_loop_repeated_exit_call_for_ever`,
`delay_slot_reloaded_test_values_dropped`: 3467 -> 2001 -> 110 -> 0. One function.
