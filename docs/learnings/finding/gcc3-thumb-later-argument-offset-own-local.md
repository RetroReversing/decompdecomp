---
title: A later call argument `x + 3` computed beside an earlier `x + 2` had its own local
kind: finding
compiler: GCC 3.0 Thumb -Os
evidence: verified
date: 2026-12-26
---

A window-title drawing branch, same compiler and flags. After the call that returns the title's length the target has
`adds r5, r4, #3; adds r4, #2` before the first of the calls that use them.

`f(x + 2, ..); g(x + 3, ..);` computes `x + 3` after `f` (750). `tx = x + 3;` right after the call that set `x`'s
neighbour, then `f(x + 2, ..); g(tx, ..);`, is exact (0). `prove_chain --families all` did not move it in 300 judged
variants. Repair: decomp-repair rule `thumb_later_argument_offset_local_before_first_call`.

One function.
