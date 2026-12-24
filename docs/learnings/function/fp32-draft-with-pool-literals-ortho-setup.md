---
title: A projection setup was the m2c draft with its pool floats as literals, under SN GCC -mfp32
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
---

A 46-instruction function that builds an orthographic projection with `guOrtho` from two `u16` screen sizes (each
converted to `f32`, halved and negated for two of the edges) and ORs a bit into a `u16` field. The target loads
`0.5f`, the near and far planes and the scale with `lui $at; lwc1`. The recorded profile was KMC GCC 2.7.2.

Source change from the current m2c draft: the four `extern f32 D_...` reads written as the literals their words hold
(`* 0.5f`, `10.0f, 5000.0f, 1.0f`); the function then compiles to the target under `sn-n64-281 ... -mfp32`.

Measured (the app's judge): draft with globals 2150 (-mfp32) and 2155 (-mfp64); draft with literals 90 (-mfp64) and
0 (-mfp32). Replacing only `0.5` by a literal in a rewrite that kept the other three as globals: 215.

Failed earlier: tuning the KMC draft (saved best 1681, a garbage compound assignment to the constant and a callee
name the symbol table no longer had) and multiplying through the other constant words.

One function; the literal rewrite itself is the library's `float_literal_global`, which the profile and draft probes
do not yet give the pool words to.
