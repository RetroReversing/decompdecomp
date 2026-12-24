---
title: A turn-advance loop: goto cursor loop, predicate flag, one-pass fence on the last store
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 128-instruction N64 routine that steps to the next player in a `do ... while`, and on a finished round calls a
function for every entry of a global pointer table. SN GCC 2.8.1, the flags above. The saved best (905) was an m2c
goto draft with fences and dead counters; a plain typed rewrite (records, `for` loops) scored 2806.

The source change, and the measured result before and after (scores, the judge used):

The app's judge, in this order:
- The table walk as a hand-rolled loop with a cursor, `cursor = T; i = 0; loop: if (i < n) { item = *cursor++; i++;
  f(item->m); goto loop; }`. A `for` is rotated (2806). `if (i++ < n) f((*cursor++)->m)` copies the old counter
  (`move v0,s1`) and loads the member before the cursor step (435 -> 125 by splitting the statements).
- The loop condition `(a && b) || c || (d && e)` with its first two terms behind a `static __inline__` predicate, or
  a flag set to 0 and then 1 (1240 -> 435). Written flat, every term branches to the loop head by itself.
- The last store before `return next;` in `do { game->current = next; } while (0);` (125 -> 0). Without it the return
  copy is made first and the store takes `$v0`.

Failed experiments that would otherwise be repeated:

At 125, none of these moved the return: `return game->current = next;`, `return game->current;`, computing into the
index variable, a `goto` to a shared return, an inline helper doing the stores and returning the value, `u32 next`,
reordering the stores before the division. `while (i++ < n)` scored 2636 and a `while (i < n)` with the split body 2196.

What is controlled evidence and what is one function:

One function. decomp-repair rules `counted_for_table_call_to_goto_cursor`, `goto_loop_postinc_cursor_call_split` and
`loop_condition_or_prefix_flag` (#5369) reproduce the first two steps; `store_value_scope` already finds the third.
The fence is scaffolding: no plain spelling of the last store was found.
