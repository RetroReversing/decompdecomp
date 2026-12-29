---
title: A sound mixer's callbacks take two arguments, and its loop bound is read before the pointer copies (old_agbcc)
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

What the function looked like: a 191-instruction GBA Thumb interrupt routine (old_agbcc, `-mthumb-interwork -O2`). Four
callbacks are loaded from a record into stack slots, GBA I/O registers are stored twice, and a counted loop calls
through the slots. The saved best (2547, 2567 under agbcc) had registers wrong nearly everywhere, a frame 4 bytes too
large, and lacked the first `strh` pair. About 30 single edits by earlier agents gained nothing.

The source change and the measured result (isolated app judge, old_agbcc):

- three of the four calls passed the loop counter as a third argument. The target only saves it: `str r2, [sp, #0x10];
  ldr r3, [sp]; bl _call_via_r3; ldr r2, [sp, #0x10]`. Two arguments: 3200 alone.
- the I/O stores are `volatile`; agbcc drops the first of two plain stores to one register. 3202 alone, 1880 with the
  two-argument calls (1880 under agbcc too).
- the pointer read after the loop is a copy made just before the loop's test (`mov r10, r4`): 60.
- the first bound is read right after the counter, before the pointer set-up (`movs r2, #0; ldr r0, [r6]; ..; mov r10,
  r4; ldrb r0, [r0]; cmp r2, r0`): `n = G->count; h = ..; c2 = c; if (i < n) do { .. } while (i < G->count);`: 0.

A typed rewrite (records, a plain `for`) first scored 4400, worse than the best, and still had the right structure: it
showed the counter in `r2` and the missing stores at once. decomp-repair rules
`thumb_callback_saved_counter_argument_dropped` (2547 -> 1880) and `thumb_loop_guard_bound_before_pointer_copies`
(1880 -> 0) take the saved best to 0 (PR 7919).

Failed: a plain `for` with the two pointers set before it (2335, the bound's load then follows them); reading both
pointers' bytes through the record each time (3650).

What is controlled evidence and what is one function: each edit was undone and judged in combination; one function.
