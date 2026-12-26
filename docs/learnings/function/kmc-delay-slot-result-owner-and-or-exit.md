---
title: A result saved in the next call's delay slot is the earlier call's, and two identical exits are one || test (KMC GCC 2.7.2, 995 -> 0)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 128-instruction menu loop. The draft had `f(); ..; n = (s8) g(0, x);`, with g's matched C `void`; the target's `jal g; addu $s0, $v0, $zero`
copies `$v0` before g runs, so the value is f's: `n = f(); ..; g(0, x);`.

Alone that is worse (995 -> 1175). It pays off with the types and the loop: `s8` for the value and the counter with `++i > n` in the test, the
`s16` parameter used directly, a `while (1)` for m2c's goto loop, and the global table named directly as an array (400, the app's judge).

The last rows: the target kept `beqz; nop; j end; move $s0, $zero` for the second of two guards, `if (A) { r = 0; break; } if (B) { r = 0; break; }`,
where ours had two `bnel`. In the jump dump the second guard's block had been moved out of the loop, to a barrier before it, and the first guard's
copy merged into it there. As `if (A || B) { r = 0; break; }` the block has a label before it and stays: 400 -> 0.

Failed (all 400): `else if`, `continue` for the outer test, `goto end`, the second test negated with the exit in its else, one ladder with a
shared `break`. A `do { } while (!C)` 410. The old goto loop with table and parameter used directly 2825 (nothing is hoisted).

The move out of the loop is read from this function's dumps, not a controlled test. Library: decomp-repair rules
`call_slot_prior_result_register`, `call_slot_prior_result_goto_loop_narrow_locals`, `identical_exit_guards_or_test` (#6598); with the existing
`global_address_table` they go 995 -> 750 -> 400 -> 0.
