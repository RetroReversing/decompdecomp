---
title: IDO 5.3 restores a signed status guard and reallocates later registers after a void call
kind: function
compiler: IDO 5.3
evidence: observation
date: 2026-12-27
---

A 91-instruction state update calls a helper that returns either -1
or the sign-extended value of a halfword. The target branches around
a call when that result is negative. On the other path it uses the
status plus one. The saved draft held the status in a `u32`, which
made its nonnegative test constant true. Changing the local to
`s32` restored the target's branch and scored 80 from 300.

The remaining differences began after an earlier helper call. That
callee runs for its side effects and has no returned value. Changing
the caller's declaration of that helper from `s32` to `void`
changed subsequent register allocation and produced a byte-identical
match. The existing `unused_result_callee_void_one` repair generated
the exact C from the signed-status candidate.

The app recorded **300 → 0** under the unchanged
`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`
profile. Typed record views scored 80 with only the signed-status
change and zero with both corrections. Giving the status helper a
signed halfword return declaration still scored 80 when the earlier
callee's declaration returned a word.
