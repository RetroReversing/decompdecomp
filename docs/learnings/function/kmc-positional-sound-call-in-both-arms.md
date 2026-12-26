---
title: A call shared through m2c's goto: written in each arm, with a lost -1 in a scratch register
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 56-instruction N64 function that plays a sound at an object's position, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32
-O2`. Both arms reach one `jal`, each having set `$a0` to `$a3` itself and stored -1 at `0x10($sp)` from `$v0`. m2c
drafts one call behind a `goto` into the other arm, with two argument locals, and loses the fifth argument.

The source change, and the measured result before and after (scores, the judge used):

The call written in each arm with its values in place, `vol = vol * volume >> 12; voice = play(clip, vol, pan, 0, -1);
if (voice != 0) { if (level != 0) { .. } }`. App judge: byte-identical.

- m2c's draft 1885 -> 1240 (copies with nested tests, values in place) -> 0 (the -1 at both calls)
- the copies with `&&` kept 505 with the -1: two adjacent register tests become `sltu; sltu; and`
- the call written once per arm but its nested test once after the `if`: 290

decomp-repair #6360: rule `m2c_shared_call_goto_arguments_in_place`, and `stack_constant_fifth_argument` now takes a
constant made in a scratch register.

Failed experiments that would otherwise be repeated:

- The saved best (651, no fifth argument, a shadowed local, copies of a copy) was a dead end: each correct edit alone is
  worse (the -1 826, the shadow gone 1341), all of them 880.
- One call after the arms, with `pan` set in both: 2619.

What is controlled evidence and what is one function:

One function. That GCC cross-jumps the two copies is read from the shared `jal`, not traced.
