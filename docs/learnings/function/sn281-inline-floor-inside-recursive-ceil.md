---
title: sn281 inline floor inside recursive ceil
kind: function
compiler: sn-n64-281
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

`func_80104D84` and its twin `func_80106914` (57 instructions each), `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`. A ceil() whose negative arm is `-floor(-x)` with floor() inlined, and floor's negative arm calls the real ceil.

The source change, and the measured result before and after (scores, the judge used):

floor as `static inline` with early returns, `t -= c;` and `return x < t ? t - 1.0 : t;`, and the literals 4503599627370496.0 and 1.0 (24 bytes of .rdata, link byte-identical): app judge 235 -> 0 on both.

Failed experiments that would otherwise be repeated:

Flat body with `*(f64 *)0xADDR` reads (235). Inline with address reads reloads 2^52 (900). Inline with if/else and one `return t` (2870-3060); if/return instead of the ternary gives `bc1t; nop; j` for `bc1fl` (405).

What is controlled evidence and what is one function:

Two twin functions of one game. The 2^52 literal shared by the outer test and the inline body is what keeps one load.
