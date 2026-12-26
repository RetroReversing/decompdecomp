---
title: A matched neighbour's body written in place twice, then a slerp (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

What the function looked like: 526 instructions, two joint rotations turned into quaternions and a slerp between them. The next
function in the file, matched, is the first 180 instructions, and again the following 180 with the other object.

The source change (isolated judge, then the app): the saved m2c draft was 17673. The neighbour's matched body with its inline
quaternion helpers, written in place twice (`&a`, `&b` for its out pointer, its `f32 rot[3]` declared once, before the quaternions),
and the slerp typed from the target: 453. The second weight's local seeded with the parameter, `s1 = t; s0 = f((1.0f - s1) * w) * inv;
s1 = (flip ? -f(s1 * w) : f(s1 * w)) * inv;` (the target's `mov.s $fs0, $fs4` before the first call): 20. The weight first in the
four sums, `a.x * s0 + s1 * b.x`: 0, in the judge and the app.

Failed experiments: the neighbour's body as one `static inline` helper called twice 17493 (its out pointer takes a saved register and
each copy has its own `rot`); the slerp as an inline helper 453, the same as in place; its `t` parameter reused for the second weight
588; a separate local for `t` 453.

What is controlled evidence and what is one function: one function. `(1.0f - t)` and `(1.0f - s1)` in the first weight are both exact.
decomp-repair rule `slerp_weight_seeded_with_parameter`.
