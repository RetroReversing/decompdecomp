---
title: SN GCC negated float literal factor, pooled floats and -mfp32 in an ortho setup (410 to 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 100-instruction N64 view setup whose last
call passes `guOrtho(m, -w/2, w/2, -h/2, h/2, 10, 5000, 1)` built from two `u16` view sizes. The saved best read
the factor, near and scale as `extern f32` pool words and had only register and order rows. The target uses only
even float registers: the project's `-mfp64` profile cannot give them.

The source change, and the measured result before and after (scores, the judge used): the app's judge.
1. The pool words written as literals (`0.5f`, `10.0f`, `1.0f`), `f32` locals for the two sizes kept:
   410 to 470 under `-mfp64`, 520 to 450 under `-mfp32`.
2. `-0.5f * w` written `-w * 0.5f` (or `0.5f * -w`): 450 to 0 under `-mfp32` (80 under `-mfp64`, register rows only).
   decomp-repair rule `negated_float_literal_factor`.

Failed experiments that would otherwise be repeated: `-(w * 0.5f)` 1447; the `u16` reads written straight in the call
arguments 2100; without the `do { } while (0)` around the setup statements 180; without the size local
assigned inside the allocation call's argument 450.

What is controlled evidence and what is one function: one function. The fence and the in-argument assignment are
scaffolding kept from the search.
