---
title: A sign-change test is two comparisons with the current value first (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

A 276-instruction N64 state machine testing twice whether a word changed sign, KMC GCC 2.7.2
`-G0 -mips3 -mgp32 -mfp32 -O2 -g`. The target computes `srl prev; nor cur; srl; and` then `bnel`.

`((cur >= 0) && (prev < 0)) || ((cur < 0) && (prev >= 0))` scored 0 (the app's judge). The same test with `prev`
written first scored 3660, and m2c's bit arithmetic `((u32) ~cur >> 31) & ((u32) prev >> 31)` kept the two sign
bits in exchanged registers (50 with everything else exact). Rule: decomp-repair `sign_change_bit_tests`.

One function; the register exchange is observed, not traced in the compiler.
