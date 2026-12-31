---
title: IDO 5.3 sequence-range free and local declaration order
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0
evidence: verified
date: 2026-12-31
---

A 31-instruction sequence-range operation checks a loader-ready flag, returns zero for an empty count, then calls the
single-sequence free routine for consecutive indices. Its target advances the sequence index and post-decrements the
count. A saved 510-point draft instead moved both in the opposite directions; a low score did not make that draft
semantically correct.

The public WESS `wess_seq_range_free` in Doom64-RE commit `205d765a8e1fa129899cc8be9558358f3a8c6c76`,
`doom64/seqloadr.c`, identifies the operation and its two `int` arguments and `int` return. This source uses signed
arithmetic. The normal domain is a nonnegative count and a sequence range whose index increments do not overflow;
negative counts and signed overflow must not be treated as portable C behavior.

With IDO 5.3 `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`, the published
control flow scored 1127 in the local judge. A faithful variant keeps a real sequence-index local, sets a result local
when entering the loop, and returns that result: 3. Declaring the sequence local before the initialized result moved
the result's stack home from `0x24($sp)` to the target's `0x20($sp)` without adding storage or changing either role:
3 → 0. A fresh app compiler trial and save verified the exact result; the saved function and all 31 diff rows were
independently checked.

The declaration-order comparison is controlled on this one source and profile. The public source and reconstructed
local-result form differ in control flow, so their scores do not isolate one edit. This is one match, not evidence
that every sequence loader uses the same ABI, code or compiler profile.
