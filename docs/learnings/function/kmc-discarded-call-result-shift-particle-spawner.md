---
title: A float call result copied in the next jal's delay slot belongs to the earlier call (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

A 234-instruction N64 particle spawner over a 12-slot pool, matched by the app judge under
`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g` (empty `nop` before `mul.s` says `-g`).

The draft read `jal f; jal f; mov.s $fs2, $fv0` as `f(); a = f();`, shifting three random numbers one call down and
giving the last to a vector rotation whose result nothing reads. `a = f(); b = f(); c = f(); g(..);` took the saved
best from 4333 to 4103. Then, in order: the float-to-halfword stores staged through narrow locals
(`staged_narrow_store`, 309), the stepped byte offsets written from the slot counter (`counter_companion`, 49), the
guarded `do { } while ((n < count) & (i < 12))` as `for` (41), and an unused `pad[2]` in a local record removed (0).

Rules: decomp-repair `m2c_discarded_call_result_shift`, `guarded_two_condition_do_while_for`. The padding drop is
not automated (repair list 1798076971-4c45).

Controlled evidence: the listed scores. One function; the shift follows from the MIPS delay slot.
