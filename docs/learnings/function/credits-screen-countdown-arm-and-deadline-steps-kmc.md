---
title: KMC GCC credits screen: a countdown's step in its own arm, and a deadline set in two statements
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 670-instruction N64 credits screen: a message loop, a five-state switch, fading pictures and scrolling text. The saved
best (m2c, 20598) was a dead end; typed C written from the target judged 565 at the first compile.

Judged: the spilled locals declared in the order of the target's frame slots 225; the start and end of the ROM file read as
one two-word record, not two globals 185; `if (ticks-- == 0) { ticks = period; ... }` written `if (ticks != 0) { ticks--; }
else { ticks = period; ... }` 85; in the inline wait, `u32 end = now() + usec;` written `end = now(); end += usec;` 0.

- The post-decrement keeps the old value in a register of its own (`move $v0, $fp; bnez $v0`); the target tests the counter
  itself and steps it in the delay slot. The other countdowns of this function do use the post-decrement.
- The last 85 points were $s7 and $fp swapped between two values. The allocator's priorities were 0.07775 (12 references,
  463 live) and 0.07772 (10, 386). The second statement of the wait makes the first value live one instruction longer
  (464), which reverses them. The wait is far from both values: when two priorities are this close, look for one
  instruction anywhere inside only one of the two lives.
- No better: the wait written without a parameter, or without the inline function; the reset value copied at other places
  before the loop (all 85); the reset value computed first and the counter copied from it 720.

decomp-repair: `postdec_zero_reset_as_nonzero_arm`; `scalar_extern_run_array` and `shared_store_constant` already do the
other two (225 -> 145 -> 105 -> 0 with the three). One function, no controlled test.
