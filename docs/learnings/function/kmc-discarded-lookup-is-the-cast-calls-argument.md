---
title: A lookup call whose result is discarded, then a call passed NULL, is one nested call (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An 81-instruction N64 script command that resolves two objects and turns one towards the other. One register row was left
after 15 attempts: the target has `move $a0, $v0` in the delay slot of the second `jal`, ours `move $a0, $zero`. The saved
best had `lookup(h, arg(s, 3)); p = (void *) resolve(NULL);`, though the first object three lines above was already
written `resolve(lookup(h, arg(s, 2)))`.

`$v0` moved to `$a0` in a `jal`'s slot is the result of the call just before it: `p = (void *) resolve(lookup(h, arg(s, 3)));`
went 5 -> 0 (the app's judge, byte-identical).

Failed before: `resolve(temp)` with the handle local (10), a `do { } while (0)` round the call (30), one shared local for
both handles (620). They all change which wrong value is passed.

decomp-repair's `call_result_into_next_argument` had this rewrite, but only for `p = resolve(..)`: the `(void *)` cast hid
the call from it. Since decomp-repair #6366 the cast is accepted, and from the saved best the rule's one child is exact.
Look for the discarded call first when a register row is an argument register taking `$zero` in place of `$v0`.
