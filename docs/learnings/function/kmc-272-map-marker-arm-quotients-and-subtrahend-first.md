---
title: KMC GCC map marker drawer with its quotients in both arms and a subtrahend loaded first
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 297-instruction N64 drawer, saved best 3507. A typed rewrite from the target judged 1352 at the first compile; two
edits were left: 195 with the first alone, 1162 with the second alone, 0 together.

- `div.s` once before a branch and again in both arms, its literal numerator in a saved float register: the quotients
  are written in each arm's product (`(x - a) * (18.0f / w)`), not held in locals set before the `if`.
- `A - B` of two word globals where the target loads `B` first: `-B + A`, or a `static inline` that takes `(lo, hi)` and
  returns `hi - lo`. Both spellings are exact here, so the target doesn't say which the original had.

decomp-repair: `float_quotient_locals_into_arm_products`, `global_difference_subtrahend_first`, after the older
`arm_private_rename` (3507 -> 1347 -> 190 -> 0). One function, no controlled test.
