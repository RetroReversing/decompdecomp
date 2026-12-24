---
title: rotation matrix three angles chained zero stores
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mfp32
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 93-instruction N64 function building a 4x4 float matrix from three angles: six calls to f64 sine and cosine
helpers, twelve products, sixteen element stores. SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp32` (the KMC GCC 2.7.2 and `-mfp64` profiles were not exact).

The source change, and the measured result before and after (scores, the judge used):

The m2c draft (a local for each product, stores in scheduled order, a zero local, an extern float) stood at 1015
in the app under KMC and 2175 under the SN profile. Written as `f32 mf[4][4]` with six `f32` sine and cosine
locals, each element's expression in its own store in row order, `mf[0][3] = mf[1][3] = mf[2][3] = 0.0f;
mf[3][0] = mf[3][1] = mf[3][2] = 0.0f;` and `mf[3][3] = 1.0f;`, it was 0 (the app's judge).

- The zeros are stored from a float register (`mtc1 $zero`, `swc1`) in the order of a chained assignment (the
  last element of each chain first). Separate `= 0.0f;` statements store `$zero` with `sw`.
- The `1.0f` is a `lui $at; lwc1` literal: an extern float with the same value scored 205.

Failed experiments that would otherwise be repeated:

Under the SN profile, from the draft: the literal alone 2810, the chained zeros alone 2180, inlining the product
temporaries with the literal in scheduled order 2725. `extern const f32` and `volatile` for the constant: 205.

What is controlled evidence and what is one function:

Two functions. A second one (95 instructions, the same six calls) written in this form from the start was exact at
the first compile (the app's judge, 2365 -> 0). The same source scored 318 under `-mfp64`: the frame was 0x48 for
the target's 0x50 and odd float registers appeared. A target that saves and uses only even float registers is the
sign to judge `-mfp32`. The chained-zero store form was compared under `-mfp32` and `-mfp64` only.
