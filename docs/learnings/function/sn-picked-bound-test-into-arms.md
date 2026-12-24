---
title: a compare against a picked value, written in each arm of the if
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 91-instruction N64 leaf stored a flag when an `s16` counter equals a bound that is one of two values:
`if (mode >= 4) v = 4; else v = frame * 2 + 5; if ((s16)*slot == v) *flag = 1;`. The target had `beql` and
the counter's `lh` in both paths, a stack pointer argument in `$t0` and the first parameter's copy in `$t1`
(ours had them the other way round).

The source change (465 -> 0 in the app's judge): write the test in each arm, the `mode < 4` arm first:
`if (mode < 4) { if ((s16)*slot == frame * 2 + 5) *flag = 1; } else { if ((s16)*slot == 4) *flag = 1; }`.
jump2 cross-jumps the two tails back into one compare and store after register allocation, so the allocator
saw two stores through the pointer. decomp-repair rule `picked_bound_test_into_arms`.

Failed: the value as a ternary inside the compare, either way round (1060); both arms in the written `>= 4`
order (560).

One function; not tested as a controlled pair elsewhere.
