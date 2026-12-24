---
title: A fade's difference repeated at each use, and a max as a conditional (KMC GCC 2.7.2 -g)
kind: function
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 264-instruction `void` function, KMC GCC 2.7.2
`-G0 -mips3 -mgp32 -mfp32 -O2 -g`, with two range fades (`c.lt.s` against 0.0f and 0.03f, then `mul.s` by 33.333336f) and
a float maximum of two globals before a `bc1tl`.

The source change, and the measured result before and after (scores, the judge used): from a typed rewrite (app judge,
`fast_judge.py`), each fade's difference written at every use (`(D - x) > 0.0f`, `(D - x) < 0.03f`, `(D - x) * K`) with no
local holding it, so its register and the compare zero's swap back (88 -> 58); the maximum as `v = (b > a) ? b : a;`, not
`v = a; if (v < b) v = b;` (58 -> 18); an unused 8-byte array for the frame (18 -> 0). decomp-repair rules
`float_fade_difference_inline`, `copy_then_raise_to_max_ternary`.

Failed experiments that would otherwise be repeated: declaration order of the float locals changed nothing; a
`static __inline__` fade helper scored 1848; `if (t <= 0.0f)` first scored 1840.

What is controlled evidence and what is one function: one function.
