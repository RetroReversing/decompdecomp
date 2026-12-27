---
title: IDO shares a new zero pair across two late double comparisons
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 43-instruction N64 arithmetic helper uses an early double zero for two guards and their default results. It then compares its fourth and first double arguments against a second zero pair in a short-circuit condition. The target clears both late lanes and reuses the late pair across the two comparisons.

Writing all zero literals as `0.0` scored 380. Writing both late zeros as `0.0f`, `0`, `(f64)0`, `(f64)0.0f`, or a mix of `0.0f` and `0` each scored 0. Changing the early zero literals to `0.0f` while retaining the late doubles also scored 0. These alternatives promote to the same zero and preserve the order of comparisons and arithmetic. An early return from the late condition scored 290 by changing the branch arrangement.

The mixed-spelling control shows that the late pair can be shared even when the two late source spellings differ. The distinct early and late pairs are the allocation feature to preserve.
