---
title: a copy written in both if/else arms and one held numerator local finish a track walk (KMC GCC 2.7.2 -g)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

A 211-instruction N64 float routine that walks linked track segments twice (to a near and a far distance).

The saved best (6080 under the project flags, 4381 with -g) was rewritten with typed records, then judged with
`fast_judge.py` and confirmed by the app.

- The address-taken cursor `node = seg;` written at the head of each arm of the first `if`/`else`, not before it:
  1460 -> 25. The target stores it in the delay slot of each arm's own jump or branch, and the else arm keeps its
  loop entry test, which the single copy loses.
- `t = (len - (dist - near)) / len` and the three like it written `(rest = len - (dist - x)) / len` with one `f32 rest`
  for all four: 25 -> 0. A separate block-local at each site leaves 25; holding only the two near sites gives 15.

The library rules are `local_copy_into_both_arm_heads` and `float_divisor_remainder_numerator_held`
(decomp-repair #5286). The first also offers moving an unrelated later copy, which scored worse (810), so it has
one child per site as well as the combined one.

This is one function; no compiler source was read for either effect.
