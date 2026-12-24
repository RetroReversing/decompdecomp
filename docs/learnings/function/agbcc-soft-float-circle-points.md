---
title: agbcc soft float loop filling a ring of points (__attribute__((const)) libcalls, a copy from a never-set local)
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 96-instruction Thumb loop writing x/y pairs: `centre + sin(a) * centre`, `a += 2pi / count`, with libgcc soft float
and fdlibm `sinf`/`cosf`. The m2c draft typed every float call as `s32` and was a `goto` loop (2540 saved best).

What gave the match, with the app's judge:

- The callees are `__floatsisf`, `__addsf3`, `__mulsf3`, `__divsf3`, `__fixunssfsi` under address names (the SDK
  signatures did not name them). Native `float` operators emit the library names, which do not link; declaring the
  address names `float ...(...) __attribute__((const))` makes agbcc treat them as libcalls, so the loop hoists the
  first conversion out as the target does (2047 with `float r = conv(x); u16 *d = p++; *d = ...`).
- The count written where it is used (`i < a * b * 2`, `conv(a * b)`) instead of an `n` local: 2047 -> 480
  (`single_use_inline` reaches it).
- `float angle;` read before set showed one missing `adds r6, r4, #0`. `float start; float angle = start;` gives that
  copy: 480 -> 0 (decomp-repair rule `uninit_copy_local`). `unused_parameter_insert` only reached 200.

Failed: native `float` operators (3807, unknown `__floatsisf`); inline `.set` aliases are refused by the judge.
Controlled evidence: the copy from a never-set local is shown on this one function.
