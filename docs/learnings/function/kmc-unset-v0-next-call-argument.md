---
title: m2c's unset $v0 handed to the next call is the result of the call before it (KMC GCC 2.7.2, 1011 -> 0)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 73-instruction script command. The draft had `f(a, b); x = g(unset_v0);` twice, because f's matched C is declared `void`; the target has
`jal f; ..; jal g; addu $a0, $v0, $zero`, so it is `x = g(f(a, b));` with f returning a value.

From the draft, with the app's judge: that edit alone 1011 -> 450; the last callee's return as `s32` with an `s32` join local 50; the join
(`goto block_5`) written out as the store and call in each arm 0. Written fresh from the matched neighbours' shape, with every call nested, it
was exact in the second batch of compiles.

Failed: one `t` shared by both lookups instead of nesting or two locals (530: the copy of `$v0` leaves the delay slot).

One function; five matched neighbours have the same nested calls. Library: decomp-repair rule `m2c_unset_v0_passed_to_next_call` (#6609), then the
existing `narrow_widening`, `callee_return_wide` and `goto_paths_written_out` reach 0.
