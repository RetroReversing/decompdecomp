---
title: kmc o1 double quotient local before rounding bias
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O1
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 53-instruction double-precision tangent of
an N64 game, the neighbour of matched sine and cosine functions. It reduces the angle by the nearest multiple of pi,
returns the reduced angle when it is tiny, else divides the sine by the cosine that a CORDIC routine writes. KMC GCC
2.7.2 `-O1`; the matched sine and cosine gave the shape. The saved best (an m2c draft, `var = -0.5; if (x >= 0.0) var =
0.5;` inside `(s32) (var + (x / PI))`) scored 1230 under the function's own SN64 profile.

The target divides before it loads 0.0 for the compare (`div.d; mtc1 $zero; mtc1 $zero; c.le.d`), with `sw $ra` in the
branch's delay slot.

The source change, and the measured result before and after (scores, the judge used): on the saved best, isolated judge
at `-O1`: 1045. The quotient in a local of its own, written before the default assignment (`q = x / PI;`): 485. That plus
the rounded value in an integer local with the conditional expression (`n = (s32) (q + (x >= 0.0 ? 0.5 : -0.5));`): 0.
The app's judge agrees on the typed spelling (0).

Failed experiments that would otherwise be repeated: the conditional expression without the integer local scored 2175;
the integer local without the conditional expression 485; `-O2` with the exact source 925, `-O2 -g` 1245, `-g` 5892;
the project's SN64 `-mfp64` profile 1955 (0.0 comes from a literal pool).

What is controlled evidence and what is one function: the edit grid above is one function, measured on the same seed.
