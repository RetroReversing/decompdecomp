---
title: GCC 2.96, a loop run once per frame buffer read back as a countdown, and a wait a held key cuts short (GBA)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 122-instruction Thumb function that draws a message on both frame buffers, then waits up to 300 frames, less when a key is
held after the first 120. Two of its calls go to work-RAM functions with six arguments. The app recorded it and its copy at
another address matched, with the same C.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded 0):

A typed source written from the target was 2155, then 75 and 15 as these were found, then 0:

- `for (i = 0; i < 2; i++) { ..; f(..); g(); }`, not `i = 1; do { ..; i--; f(..); g(); } while (i >= 0);`. The step reads as if it stood
  above the last two calls, and the start value comes after the constants moved out of the loop. With the step written there
  in a counting-up loop the `subs` lands after `f`'s arguments (75); in the `for` header it is among them, as in the target (15).
- The key test in the wait loop is `held = p->keys; mask = 1; mask &= held; if (mask || i > 300) break;`. With `keys & 1` the 1 is
  hoisted into a saved register. With `mask &= p->keys` straight from the member, the address takes the wrong register (15).
- The wait is a real loop. As a `goto` loop the global's address is loaded inside it.
- `p->b = -1;` before `p->a = 0;`, though the target stores the zero first: the other order makes -1 with `subs r3, #1` from the zero.
- The work-RAM callees and the others whose result is unread are `void`; as `s32` the `r0` argument of a call is set last.

From m2c's draft, with the two work-RAM callees and the pointer global named by hand (1930), repairs alone reach 0:

| step | score |
| --- | --- |
| `thumb_countdown_step_above_calls_count_up` | 1580 |
| `goto_wait_loop_masked_key_break` | 1375 |
| `thumb_zero_store_after_minus_one` | 2360 |
| `thumb_scaled_halfword_index_member_arrays` | 340 |
| `discarded_result_void`, every callee | 30 |
| `loop_counter_chain`, one counter for both loops | 0 |

The 2360 is not a wrong step: the source was one word too long there, so every pool address after it moved, and leaving
the step out ends at 1515 instead of 30.

Failed experiments that would otherwise be repeated:

- The wait as nested `do`/`while` loops, as one `do { } while (i++ <= 120 || (!(keys & 1) && i <= 300))` or as `while (1)` with
  `continue`: all have the hoisted 1, and are a word longer (2280 to 2425).
- `for (i = 1; i <= 300;)` tests the bound before the first pass (880).
- `prove_chain.py --families all` from the 1930 source, without the two new rules, stopped at 1325 at its cap of 400 variants.

What is controlled evidence and what is one function: the scores are each one edit apart on this function and its copy. That
the loop pass reverses the counter and the second scheduler lifts its step over the calls is read from the output and from
`countdown_loop_count_up`'s account of loop.c, not from this function's dumps.
