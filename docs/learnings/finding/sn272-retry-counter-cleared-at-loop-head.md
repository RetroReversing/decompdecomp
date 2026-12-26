---
title: move $a0, $v0 for move $a0, $s0 after a call's result is copied - the retry loop behind it clears its counter at the head (SN GCC 2.7.2)
kind: finding
compiler: sn-n64-272-0006 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function looked like: a 454-instruction N64 menu. One row was left (5): the target has `move $s0, $v0; move $a0, $v0`
after a call, ours `move $s0, $v0; move $a0, $s0`. A retry loop follows, a counter `n` of failures in it.

The source change, and the measured result (fast_judge and the app's judge): `n = 0` before the work that leads to the
loop and again as the loop's last statement, after `if (n != 2 || ..) { break; }`, became one `n = 0` at the head of the
loop: 5 -> 0. `for`, `k = n` or `k = 0` for the inner counter all give 0; only the place of the clear matters.

Why (reorg.c, read in the source and the dumps): `fill_slots_from_thread` follows a branch's thread past `s0 = v0; a0 = s0` and
rewrites the second copy to `a0 = v0`, but only while the call it scans past still has an empty delay slot. With the
clear at the head, the loop's back branch steals it, its label dies, and the earlier call takes it only in
the second pass, so in the first one the slot is still empty.

Failed experiments that would otherwise be repeated: `n = 0` moved to other places before the loop (after the allocation or
after the next call): 5.

What is controlled evidence and what is one function: one function; three spellings with the clear at the head are exact.
decomp-repair rule `retry_loop_counter_reset_at_head`.
