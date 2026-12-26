---
title: A best-slot scan is a plain counted for; the 8-byte frame hole is the loop's own (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: verified
date: 2026-12-26
---

A 53-instruction N64 voice allocator (`-G0 -mips3 -mgp32 -mfp32 -O2`): it scans records for a free one, keeps the lowest
priority seen, then starts the voice found. The saved best (210) was m2c's `for (;;)` with a `continue`, the counter
stepped before the inner tests, and an unused `volatile u64` to fill the frame. One row differed: the target has a `nop`
in the slot of the inner `beqz`, ours the loop test's `slt`.

The source is `for (i = 0; i < N; i++, p++) { if (p->used == 0) { r = f(p, ..); goto out; } if (p->a != 0 && p->b < low)
{ .. } }`: 0 in the app's judge at the first compile, with no `volatile` local. The `for` leaves the 8 frame bytes by
itself; keeping the pad as well gives 4, and dropping it from the `for (;;)` form gives 214.

Only the step's place matters for the row: moving `i += 1;` below the inner tests in the `for (;;)` form is 0 as well.
The early call written as `return` with the tail repeated is 570; `r = 0;` set before the last test is 1375.

Repair: the library already had it. `step_before_guard_block_after` reaches 0 from the saved best in one step
(`prove_chain --families all`); the best had not been searched with it.
