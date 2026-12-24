---
title: loop head record pointer and shared arm literal
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 510-instruction scoreboard drawer: a 14-row loop that stores a member of a global record at the loop head, calls a
draw helper in both arms of `if (i & 1)`, restores the member from a saved value, then prints the row's columns.

From a typed rewrite (2179, judged with the app's judge):

- The record's member stored through a pointer set at the loop head, `hud = &G; hud->m = 2;` (draw calls still pass
  `&G`): 2179 -> 34. Without it the hoisted record address takes the last saved register and the saved member value
  is spilled; with it the value gets `$fp` and the address is rebuilt in `$t0`, as in the target.
- The colour component both arms pass, `0x70`, held in `u8 green = 0x70;` declared at the function's head: 34 -> 0.
  An `s32`/`u32`/`register s32` local gave 55, `const s32` 34, a `u8` local declared inside the loop body 34.
- The loop's exit test stays at the head only when the loop cannot be rotated: an inline `a < b` test, a statement
  expression or `for (;;) { if (i >= 14) goto done; ...}` with `done:` after the loop all work; a plain `for`, or
  `break` in place of the `goto`, moves the test to the bottom (2559).

Both edits are the library rules `loop_head_global_member_through_pointer` and `arm_shared_literal_byte_local`
(2179 -> 34 -> 0 from their own output). `prove_chain` with all families stopped at 1709 (400-variant cap) before them.

Failed: the pointer covering the draw calls and the restore too (964 to 1255); a pointer set before the loop (1085).

One function; the allocation explanation is read from the pass dumps, not from the compiler's source (hypothesis).
