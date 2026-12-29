---
title: KMC gcc 2.7.2 - an unread float return keeps $f0, so later float loads take $f2/$f4/$f6
kind: function
compiler: gcc-2.7.2-kmc
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: a 43-instruction scaled vector add
(`out += (b - a) * f(n)`), `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g`. The only differing rows were the float
registers of the three `out` fields: target `$f4`/`$f6`/`$f2`, ours `$f2`/`$f4`/`$f0`.

The source change, and the measured result before and after (scores, the judge used): the function returns the
call's float result (`f32 func(...)`, `return s;`) although no caller reads it, keeping `$f0` live to the exit.
45 -> 0 on the app's judge. From m2c's draft (40): the rule `void_returns_float_call_result` (decomp-repair #8097),
then `commuted_factor_sites`, 0.

Failed experiments that would otherwise be repeated: reordering statements and locals, `dx *= s` before the adds,
loading `out` into locals first, static inline vector helpers (all 45 or worse).

What is controlled evidence and what is one function: one function.
