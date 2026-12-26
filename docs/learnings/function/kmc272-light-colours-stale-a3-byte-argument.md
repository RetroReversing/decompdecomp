---
title: A byte left in $a3 read as a call's fourth argument keeps the next call's loads down (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

A camera set-up that calls one colour helper five times and stores the three bytes it returns in a frame buffer to light globals
(190 instructions, an N64 game). The saved best scored 480 with order rows only: the target loads the next call's
`$a0` and `$a1` right after each `jal`, ours loaded them after the byte stores.

The source changes, from the saved best (app's judge, standalone):

- the fourth argument `buf[2]` dropped from the two calls that had it (the helper's matched C takes three; `$a3` only held the
  third byte for the stores before the call): 505 alone;
- the two `do { } while (0)` fences opened: 700 alone;
- both: 0.

`signatures.py` says to keep such an argument unless the register "only still held a temporary there". The sign that it did: the
target stores that register (`lbu $a3, 0x12($sp)` then `sb $a3`) and other calls of the same helper pass three.

decomp-repair rule `stale_a3_byte_argument_dropped_fences_opened` offers both as one child (480 -> 0).
One function; the scores of the single edits are controlled.
