---
title: A tail written in each arm, a staged nested compare and one local per loop (2320 -> 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 184-instruction state handler with two near-identical loops that make virtual calls (a vtable record of a `s16`
delta and a function pointer, in a `static __inline__` helper) and a chain of tests ending in calls. SN GCC 2.8.1,
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The source change, and the measured result before and after (scores, the judge used):
The app's judge. The saved best (6030) was far off, so the function was written again with typed records: 2320.
- A constant written before an `if`/`else` that never names the local, moved after it: 2320 -> 1930.
- `if (a) { A; } else if (b) { B; return; } T; return;` written as three arms with `T` in the first and last: 1930 ->
  850 (800 with a second local for the later flags).
- The second loop compares a comparison with its own bound (`slti; slti; bnel`). Written directly, `(v < 4) < 4`
  folds away; with the inner result held in a local it survives: 800 -> 90.
- The second loop counted by its own local: 90 -> 10. The inner result in a local used for nothing else: 0.

Failed experiments that would otherwise be repeated:
`(v < 4) < 4` written in the condition. The inner result held in the flag local the function already had leaves the
second `slti` in another register.

What is controlled evidence and what is one function:
One function. decomp-repair rules `local_init_past_if_else`, `return_arm_tail_into_arms` and
`nested_comparison_staged` give 2320 -> 130 from the first typed rewrite, and `normalized_phase_chain` then
`arm_private_rename` reach 0.
