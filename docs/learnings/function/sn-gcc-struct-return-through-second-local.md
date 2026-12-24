---
title: A returned struct copied twice is kept through a second local (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
---

A 58-instruction function that takes a three-`f64` struct by value and returns one (the length, then the division by it,
both through matched callees). The target copies the callee's struct twice: call slot, then a local, then the returned
record. Compiler: sn-n64-281 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`.

The source change, judged by the app: `T result; result = f(v, g(v)); return result;` scored 2145 (frame 0x48 for 0x60,
one copy missing); `T result; T temp; temp = f(v, g(v)); result = temp; return result;` scored 0. The returned local is
declared first: with `temp` declared first the two frame slots swap (19, stack rows only). Repair:
`struct_return_through_temp`.

Failed experiments: `return f(v, g(v));` 2625; `T result = f(...); return result;` 2145; holding the float argument in a
named local 2145. The m2c draft and a long search kept the parameter as scalar words and stalled at 1383.

Controlled evidence: one function; the scores above are single-source changes against the same body.
